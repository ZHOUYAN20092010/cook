"""
HTTP 控制器：解析请求 → 调 service → 返回 JSON。

路由总表（文件底部 register）：
  GET    /health                  存活检查
  GET    /api/recipes             列表（?q=&category=&tag=&favorite=1&cooked=yes|no&bake=yes|no）
  POST   /api/recipes             新建，201
  GET    /api/recipes/{id}        详情
  PUT/PATCH /api/recipes/{id}     部分更新
  DELETE /api/recipes/{id}        删除，204
  POST   /api/recipes/{id}/cover  上传封面（multipart，字段名 file）
  GET    /api/recipes/{id}/cook-logs   这道菜的全部做菜记录
  POST   /api/recipes/{id}/cook-logs   打卡做菜 {cooked_on, note}
  DELETE /api/cook-logs/{log_id}  删除一条做菜记录
  GET    /api/calendar?month=YYYY-MM   月度日历
  GET    /api/stats               食谱 / 烘焙 / 收藏 / 做菜总数（食谱计数不含烘焙）
  GET    /api/categories          分类候选（带数量；?bake=yes|no 按模块统计）
  GET    /api/features            功能开关快照（前端据此隐藏入口）
  --- 以下为食材保管（预留，FEATURE_PANTRY=1 才放行，否则 501） ---
  GET    /api/pantry              在库食材（含 days_left / status）
  POST   /api/pantry              新增食材，201
  GET    /api/pantry/{id}         单条
  PUT/PATCH /api/pantry/{id}      部分更新
  DELETE /api/pantry/{id}         删除（吃完 / 丢弃），204
  GET    /api/pantry/suggestions?days=&limit=  临期食材反查能做的菜
  --- 以下为联动「屯屯鼠」（只读，不受 FEATURE_PANTRY 限制） ---
  GET    /api/kitchen?days=&limit=  能做 / 差一点 / 临期推荐，一次拿全
  GET    /api/kitchen/status        屯屯鼠数据源连通性
  GET    /api/kitchen/recipe/{id}   单道菜的备料情况（详情页用）
  --- 以下为咖啡 / 调酒两个模块（同一张 drinks 表，kind=coffee|cocktail） ---
  GET    /api/drinks?kind=coffee|cocktail&q=&method=&tag=&favorite=1  列表
  POST   /api/drinks              新建配方，201
  GET    /api/drinks/{id}         配方详情
  PUT/PATCH /api/drinks/{id}      部分更新
  DELETE /api/drinks/{id}         删除，204
  POST   /api/drinks/{id}/cover   上传成品图（multipart，字段名 file）

【加接口】先在 service 写业务函数，再来这里加 handler 和 register 一行。
"""

from __future__ import annotations

from typing import Any

from aiohttp import web

import service
from errors import ApiError


def _cfg(request: web.Request) -> Any:
    return request.app["cfg"]


def _recipe_id(request: web.Request) -> int:
    try:
        return int(request.match_info["id"])
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "食谱 id 必须是整数") from exc


def _int_id(request: web.Request, label: str) -> int:
    try:
        return int(request.match_info["id"])
    except (TypeError, ValueError) as exc:
        raise ApiError(400, f"{label} id 必须是整数") from exc


def _query_int(value: str, label: str, default: int | None = None) -> int | None:
    """查询参数里的整数；空串用 default，非数字直接 400。"""
    if not value.strip():
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ApiError(400, f"{label}必须是整数") from exc


def _require_pantry(cfg: Any) -> None:
    """功能开关：关着的时候接口明确回「未启用」，而不是假装 404。"""
    if not cfg.feature_pantry:
        raise ApiError(501, "食材保管模块未启用，设置 FEATURE_PANTRY=1 后重启后端")


async def _json_body(request: web.Request) -> Any:
    try:
        return await request.json()
    except (ValueError, web.HTTPException) as exc:
        raise ApiError(400, "请求体不是合法 JSON") from exc


async def health(_: web.Request) -> web.StreamResponse:
    return web.json_response({"ok": True})


async def list_recipes(request: web.Request) -> web.StreamResponse:
    params = request.rel_url.query
    return web.json_response(
        service.list_recipes(
            _cfg(request),
            q=params.get("q", ""),
            category=params.get("category", ""),
            tag=params.get("tag", ""),
            favorite=params.get("favorite", "") in ("1", "true", "True"),
            cooked=params.get("cooked", ""),
            bake=params.get("bake", ""),
        )
    )


async def create_recipe(request: web.Request) -> web.StreamResponse:
    return web.json_response(
        service.create_recipe(_cfg(request), await _json_body(request)), status=201
    )


async def get_recipe(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.get_recipe(_cfg(request), _recipe_id(request)))


async def update_recipe(request: web.Request) -> web.StreamResponse:
    return web.json_response(
        service.update_recipe(
            _cfg(request), _recipe_id(request), await _json_body(request)
        )
    )


async def delete_recipe(request: web.Request) -> web.StreamResponse:
    service.delete_recipe(_cfg(request), _recipe_id(request))
    return web.Response(status=204)


async def list_categories(request: web.Request) -> web.StreamResponse:
    return web.json_response(
        service.list_categories(_cfg(request), bake=request.rel_url.query.get("bake", ""))
    )


async def _read_cover(request: web.Request) -> tuple[str, bytes]:
    """从 multipart 里取名为 file 的图片字段。"""
    try:
        reader = await request.multipart()
    except (AssertionError, ValueError, web.HTTPException) as exc:
        raise ApiError(400, "请用 multipart/form-data 上传图片，字段名 file") from exc
    field = await reader.next()
    if field is None or field.name != "file":
        raise ApiError(400, "请选择名为 file 的图片字段")
    content_type = field.headers.get("Content-Type", "")
    content = await field.read(decode=False)
    return content_type, content


async def upload_cover(request: web.Request) -> web.StreamResponse:
    content_type, content = await _read_cover(request)
    image = service.save_cover(
        _cfg(request), _recipe_id(request), content_type, content
    )
    return web.json_response({"image": image})


async def recipe_cook_logs(request: web.Request) -> web.StreamResponse:
    recipe_id = _recipe_id(request)
    if request.method == "POST":
        body = await _json_body(request)
        log = service.add_cook_log(
            _cfg(request),
            recipe_id,
            body.get("cooked_on") if isinstance(body, dict) else None,
            body.get("note", "") if isinstance(body, dict) else "",
        )
        return web.json_response(log, status=201)
    return web.json_response(service.list_cook_logs(_cfg(request), recipe_id))


async def remove_cook_log(request: web.Request) -> web.StreamResponse:
    try:
        log_id = int(request.match_info["id"])
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "记录 id 必须是整数") from exc
    service.delete_cook_log(_cfg(request), log_id)
    return web.Response(status=204)


async def month_calendar(request: web.Request) -> web.StreamResponse:
    return web.json_response(
        service.calendar(_cfg(request), request.rel_url.query.get("month", ""))
    )


async def get_stats(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.stats(_cfg(request)))


async def get_features(request: web.Request) -> web.StreamResponse:
    return web.json_response(service.features(_cfg(request)))


async def pantry_collection(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    _require_pantry(cfg)
    if request.method == "POST":
        item = service.create_pantry_item(cfg, await _json_body(request))
        return web.json_response(item, status=201)
    return web.json_response(service.list_pantry(cfg))


async def pantry_item(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    _require_pantry(cfg)
    item_id = _int_id(request, "食材")
    if request.method == "DELETE":
        service.delete_pantry_item(cfg, item_id)
        return web.Response(status=204)
    if request.method in ("PUT", "PATCH"):
        return web.json_response(
            service.update_pantry_item(cfg, item_id, await _json_body(request))
        )
    return web.json_response(service.get_pantry_item(cfg, item_id))


async def pantry_suggestions(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    _require_pantry(cfg)
    params = request.rel_url.query
    return web.json_response(
        service.pantry_suggestions(
            cfg,
            days=_query_int(params.get("days", ""), "临期天数"),
            limit=_query_int(params.get("limit", ""), "条数", 20) or 20,
        )
    )


# ------------------------------------------------- 联动「屯屯鼠」（只读）
#
# 这三个接口不归 FEATURE_PANTRY 管：它们读的是另一个加载项的库存，
# 本地 pantry 开关关着也有意义（没配本地表时 source.origin = none）。
# 连不上屯屯鼠不会 5xx，统一回 200 + source.ok=false，页面自己降级。


async def kitchen_plan(request: web.Request) -> web.StreamResponse:
    """GET /api/kitchen?days=3&limit=40&refresh=1 —— 能做 / 差一点 / 临期推荐，一次拿全。"""
    params = request.rel_url.query
    return web.json_response(
        await service.kitchen_plan(
            _cfg(request),
            days=_query_int(params.get("days", ""), "临期天数"),
            limit=_query_int(params.get("limit", ""), "条数", 40) or 40,
            refresh=params.get("refresh", "") in ("1", "true", "True"),
        )
    )


async def kitchen_source(request: web.Request) -> web.StreamResponse:
    """GET /api/kitchen/status —— 数据源连通性（页面顶部的连接状态用）。"""
    return web.json_response(await service.kitchen_source(_cfg(request)))


async def kitchen_recipe(request: web.Request) -> web.StreamResponse:
    """GET /api/kitchen/recipe/{id} —— 单道菜的备料情况（详情页用）。"""
    return web.json_response(
        await service.kitchen_recipe(
            _cfg(request),
            _recipe_id(request),
            days=_query_int(request.rel_url.query.get("days", ""), "临期天数"),
        )
    )


# ------------------------------------------------- 咖啡 / 调酒
#
# 两个模块共用一组接口，列表用 ?kind=coffee|cocktail 区分；
# 详情 / 更新 / 删除只看 id，前端按返回的 kind 回到对应模块。


async def drink_collection(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    if request.method == "POST":
        return web.json_response(service.create_drink(cfg, await _json_body(request)), status=201)
    params = request.rel_url.query
    return web.json_response(
        service.list_drinks(
            cfg,
            kind=params.get("kind", ""),
            q=params.get("q", ""),
            method=params.get("method", ""),
            tag=params.get("tag", ""),
            favorite=params.get("favorite", "") in ("1", "true", "True"),
        )
    )


async def drink_item(request: web.Request) -> web.StreamResponse:
    cfg = _cfg(request)
    drink_id = _int_id(request, "配方")
    if request.method == "DELETE":
        service.delete_drink(cfg, drink_id)
        return web.Response(status=204)
    if request.method in ("PUT", "PATCH"):
        return web.json_response(
            service.update_drink(cfg, drink_id, await _json_body(request))
        )
    return web.json_response(service.get_drink(cfg, drink_id))


async def upload_drink_cover(request: web.Request) -> web.StreamResponse:
    content_type, content = await _read_cover(request)
    image = service.save_drink_cover(
        _cfg(request), _int_id(request, "配方"), content_type, content
    )
    return web.json_response({"image": image})


def register(app: web.Application) -> None:
    app.router.add_get("/health", health)
    app.router.add_get("/api/recipes", list_recipes)
    app.router.add_post("/api/recipes", create_recipe)
    app.router.add_get("/api/recipes/{id}", get_recipe)
    app.router.add_put("/api/recipes/{id}", update_recipe)
    app.router.add_patch("/api/recipes/{id}", update_recipe)
    app.router.add_delete("/api/recipes/{id}", delete_recipe)
    app.router.add_post("/api/recipes/{id}/cover", upload_cover)
    app.router.add_get("/api/recipes/{id}/cook-logs", recipe_cook_logs)
    app.router.add_post("/api/recipes/{id}/cook-logs", recipe_cook_logs)
    app.router.add_delete("/api/cook-logs/{id}", remove_cook_log)
    app.router.add_get("/api/calendar", month_calendar)
    app.router.add_get("/api/stats", get_stats)
    app.router.add_get("/api/categories", list_categories)
    app.router.add_get("/api/features", get_features)
    # 食材保管：suggestions 必须先于 {id} 注册，否则会被当成 id 去解析
    app.router.add_get("/api/pantry/suggestions", pantry_suggestions)
    app.router.add_get("/api/pantry", pantry_collection)
    app.router.add_post("/api/pantry", pantry_collection)
    app.router.add_get("/api/pantry/{id}", pantry_item)
    app.router.add_put("/api/pantry/{id}", pantry_item)
    app.router.add_patch("/api/pantry/{id}", pantry_item)
    app.router.add_delete("/api/pantry/{id}", pantry_item)
    # 联动屯屯鼠：/status 与 /recipe/{id} 都写在 /api/kitchen 之后，语义上更好读
    app.router.add_get("/api/kitchen", kitchen_plan)
    app.router.add_get("/api/kitchen/status", kitchen_source)
    app.router.add_get("/api/kitchen/recipe/{id}", kitchen_recipe)
    # 咖啡 / 调酒：/api/drinks 集合与 /{id} 分开注册
    app.router.add_get("/api/drinks", drink_collection)
    app.router.add_post("/api/drinks", drink_collection)
    app.router.add_get("/api/drinks/{id}", drink_item)
    app.router.add_put("/api/drinks/{id}", drink_item)
    app.router.add_patch("/api/drinks/{id}", drink_item)
    app.router.add_delete("/api/drinks/{id}", drink_item)
    app.router.add_post("/api/drinks/{id}/cover", upload_drink_cover)
