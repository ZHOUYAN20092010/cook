"""
进程入口：日志、中间件、路由、静态托管、启动。

启动链路：main() → config.load() → create_app()（建库 + 挂路由）→ web.run_app()。
生产环境由后端直接托管 frontend/dist，开发时前端走 Vite（5173 代理 /api）。
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# 允许 `python backend/app.py` 与 `python -m backend.app` 两种运行方式
sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp import web  # noqa: E402

import config  # noqa: E402
import db  # noqa: E402
import routes  # noqa: E402
from errors import ApiError  # noqa: E402

log = logging.getLogger("cook")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


class JsonFormatter(logging.Formatter):
    """一行一个 JSON 日志，附带请求上下文。"""

    _EXTRA = ("request_id", "method", "path", "status", "ms", "port", "db")

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in self._EXTRA:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


@web.middleware
async def error_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """最外层：把所有异常翻译成规范 JSON。"""
    try:
        return await handler(request)
    except ApiError as exc:
        return web.json_response({"error": exc.message}, status=exc.status)
    except web.HTTPException as exc:
        if exc.status < 400:
            raise
        return web.json_response({"error": exc.reason}, status=exc.status)
    except Exception:
        log.exception("unhandled error: %s %s", request.method, request.path)
        return web.json_response({"error": "服务器内部错误"}, status=500)


@web.middleware
async def access_log(request: web.Request, handler: Any) -> web.StreamResponse:
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    started = time.perf_counter()
    status = 500
    try:
        response = await handler(request)
        status = response.status
        response.headers["X-Request-ID"] = request_id
        return response
    except ApiError as exc:
        # 错误中间件在外层，异常会穿过这里；先记下真实状态码再往上抛
        status = exc.status
        raise
    except web.HTTPException as exc:
        status = exc.status
        raise
    finally:
        log.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "status": status,
                "ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )


@web.middleware
async def cors_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """只为跨域调试：CORS_ORIGINS 配了来源才回 Access-Control-* 头。"""
    if request.method == "OPTIONS":
        response: web.StreamResponse = web.Response(status=204)
    else:
        response = await handler(request)
    origin = request.headers.get("Origin")
    allowed = request.app["cfg"].cors_origins
    if origin and (origin in allowed or "*" in allowed):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        response.headers["Vary"] = "Origin"
    return response


def _ingress_prefix(request: web.Request) -> str:
    """
    当前请求的 ingress 前缀；直连（含 8101 反代）时返回空串。

    HA 的 Supervisor 把侧栏面板的请求原样转发进来，路径前挂着
    /api/hassio_ingress/<token>，同时用 X-Ingress-Path 头把这段也告诉我们。
    token 每次重启加载项都会重新生成，所以只能从请求里读，不能写死。

    这段会被拼进 HTML 的 <base href>，只接受干净的路径形态，防止头注入。
    """
    prefix = request.headers.get("X-Ingress-Path", "").rstrip("/")
    if not prefix.startswith("/") or any(c in prefix for c in '<>"\' \t\r\n'):
        return ""
    return prefix


def _strip_ingress(path: str, prefix: str) -> str:
    """把路径上的 ingress 前缀去掉，得到加载项自己能理解的路径。"""
    if prefix and (path == prefix or path.startswith(prefix + "/")):
        return path[len(prefix):] or "/"
    return path


class IngressRouter(web.UrlDispatcher):
    """
    路由匹配前先剥掉 ingress 前缀。

    不做这一步，/api/hassio_ingress/<token>/api/recipes 就匹配不到 /api/recipes，
    会掉进 SPA catch-all 返回一段 HTML，前端拿它当 JSON 解析直接报错；
    静态资源同理，/assets/x.js 会被当成不存在的文件而回 index.html → 白屏。

    必须在 router 层剥：aiohttp 的中间件跑在路由匹配之后，那时改 rel_url 已经晚了。
    """

    async def resolve(self, request: web.Request) -> Any:  # type: ignore[override]
        prefix = _ingress_prefix(request)
        if prefix:
            request = request.clone(
                rel_url=request.rel_url.with_path(_strip_ingress(request.path, prefix))
            )
        return await super().resolve(request)


@web.middleware
async def frame_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """允许被 Home Assistant 仪表盘的 iframe / 网页卡片嵌入。

    aiohttp 默认不写 X-Frame-Options，但有些反代（Nginx、Caddy、HA 插件网关）
    会补一个 DENY，这里主动清掉，并用 CSP frame-ancestors 明确放行范围。
    """
    response = await handler(request)
    ancestors = request.app["cfg"].frame_ancestors or ("*",)
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors " + " ".join(ancestors)
    )
    if "X-Frame-Options" in response.headers:
        del response.headers["X-Frame-Options"]
    # 嵌入时页面会被反复重建，静态入口别缓存太久，改了前端能立刻看到
    if request.path == "/":
        response.headers["Cache-Control"] = "no-cache"
    return response


def _setup_media(app: web.Application, media_dir: str) -> None:
    """托管封面图。必须挂在 SPA catch-all 之前，否则 /media/x.jpg 会被当成前端路由。"""
    root = Path(media_dir)
    root.mkdir(parents=True, exist_ok=True)
    app.router.add_static("/media", root, name="media", show_index=False)
    log.info("serving media from %s", root)


def _setup_static(app: web.Application, static_dir: str) -> None:
    """托管 Vite 构建产物；/api/* 找不到返回 404，不回 index.html。"""
    root = Path(static_dir)
    index = root / "index.html"
    if not index.is_file():
        log.warning("static not ready: %s（开发时用 vite dev server 即可）", root)
        return

    root_resolved = root.resolve()
    # 只读一次：index.html 内容构建时就定死了，每次请求都读盘没必要
    index_html = index.read_text(encoding="utf-8")

    def index_response(request: web.Request) -> web.StreamResponse:
        """
        返回 index.html，并把 <base href> 换成当前入口的前缀。

        资源在 index.html 里都是相对路径（./assets/…），靠 base 决定相对谁解析：
        直连时是 "/"，ingress 面板下必须是 /api/hassio_ingress/<token>/，
        否则深层路由（/recipe/1）刷新时会去 HA Core 的 /recipe/assets/ 找文件。
        """
        html = index_html
        prefix = _ingress_prefix(request)
        if prefix:
            html = html.replace('<base href="/"', f'<base href="{prefix}/"', 1)
        # index.html 里写死了当前构建的 JS/CSS 哈希名，缓存住就会一直指向旧文件
        return web.Response(
            text=html,
            content_type="text/html",
            headers={"Cache-Control": "no-cache"},
        )

    async def index_handler(request: web.Request) -> web.StreamResponse:
        return index_response(request)

    async def spa_handler(request: web.Request) -> web.StreamResponse:
        tail = request.match_info.get("tail", "")
        if tail.startswith("api/"):
            raise web.HTTPNotFound()
        candidate = (root / tail).resolve()
        if root_resolved in candidate.parents and candidate.is_file():
            return web.FileResponse(candidate)
        return index_response(request)

    app.router.add_get("/", index_handler)
    app.router.add_get("/{tail:.*}", spa_handler)
    log.info("serving static from %s", root)


async def _on_startup(app: web.Application) -> None:
    cfg: config.Config = app["cfg"]
    log.info(
        "started",
        extra={"port": cfg.port, "db": cfg.db_path},
    )


def create_app(cfg: config.Config) -> web.Application:
    # 顺序：先建库 → 挂 API → 最后挂静态 catch-all
    db.init_db(cfg.db_path)
    app = web.Application(
        # 自定义 router：ingress 面板的请求路径带 /api/hassio_ingress/<token> 前缀，
        # 在匹配前剥掉，路由表才能只写一份（详见 IngressRouter 的说明）。
        router=IngressRouter(),
        middlewares=[frame_middleware, error_middleware, access_log, cors_middleware],
        client_max_size=8 * 1024 * 1024,  # 封面上传上限 5MB，留点余量给 multipart
    )
    app["cfg"] = cfg
    routes.register(app)
    _setup_media(app, cfg.media_dir)
    _setup_static(app, cfg.static_dir)
    app.on_startup.append(_on_startup)
    return app


def main() -> None:
    setup_logging()
    try:
        cfg = config.load()
    except config.ConfigError as exc:
        log.error("配置错误: %s", exc)
        raise SystemExit(2) from exc

    web.run_app(create_app(cfg), host="0.0.0.0", port=cfg.port, print=None)


if __name__ == "__main__":
    main()
