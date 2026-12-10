"""
配置收口：环境变量 + HA 加载项的 /data/options.json → Config。启动时校验，不合法直接退出。

借鉴「过期啦」的做法：业务代码只读 Config，不直接读 os.getenv。
读取优先级：环境变量 > /data/options.json > 代码默认值。

【加配置项】Config 加字段 → load() 里读一次 → 想让用户在 HA 界面改就同步
config.yaml 的 options + schema → .env.example 补样例。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pantry_source

BASE_DIR = Path(__file__).resolve().parent


class ConfigError(RuntimeError):
    """配置缺失或非法，由 app.main() 捕获后退出。"""


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} 必须是整数，当前值：{raw!r}") from exc


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} 必须是数字，当前值：{raw!r}") from exc


def _env_bool(name: str, default: bool = False) -> bool:
    """功能开关统一口径：1/true/yes/on 为开，其余非空值为关。"""
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _env_list(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return ()
    return tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())


def _split_list(raw: str) -> tuple[str, ...]:
    """options 里的逗号文本 → 元组；中文逗号也认。"""
    text = (raw or "").replace("，", ",")
    return tuple(item.strip() for item in text.split(",") if item.strip())


def _load_options() -> dict[str, Any]:
    """HA 加载项把界面里填的配置写到 /data/options.json；本地开发没有这个文件。"""
    path = Path("/data/options.json")
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@dataclass(frozen=True)
class Config:
    """只读配置快照。"""

    port: int
    db_path: str
    static_dir: str
    media_dir: str
    cors_origins: tuple[str, ...]
    # 允许哪些页面把这套界面嵌进 iframe（Home Assistant 仪表盘用）。
    # 默认 "*"：家里局域网随便嵌；要收紧就写 HA 的地址，如 http://homeassistant.local:8123
    frame_ancestors: tuple[str, ...]
    # 功能开关：食材保管（在库 / 临期 / 反查能做的菜）。
    # 默认关，接口先留着；打开后前端才显示入口。表结构一直存在，开开关不用改库。
    feature_pantry: bool
    # 临期阈值（天），也是反查接口的默认值。
    pantry_expiring_days: int
    # 联动「过期啦」：留空表示自动探测（HA 容器名 → 127.0.0.1:8100）。
    # 填了就只试这一个地址，家里换了端口 / 反代时用得上。
    pantry_source_url: str
    # 单次 HTTP 超时（秒）与快照缓存（秒）。缓存让过期啦不在时页面不卡。
    pantry_source_timeout: float
    pantry_cache_seconds: int
    # 常备调味料：菜谱里出现这些就算「有」，不计入缺料。
    pantry_staples: tuple[str, ...]


def load() -> Config:
    options = _load_options()

    def _text(env_name: str, option_key: str, default: str = "") -> str:
        """环境变量优先，其次 options.json，最后默认值。"""
        value = os.getenv(env_name, "").strip()
        if value:
            return value
        option = options.get(option_key)
        return str(option).strip() if option not in (None, "") else default

    def _int(env_name: str, option_key: str, default: int) -> int:
        if os.getenv(env_name, "").strip():
            return _env_int(env_name, default)
        option = options.get(option_key)
        if option in (None, ""):
            return default
        try:
            return int(option)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"options.{option_key} 必须是整数") from exc

    def _flag(env_name: str, option_key: str, default: bool = False) -> bool:
        if os.getenv(env_name, "").strip():
            return _env_bool(env_name, default)
        option = options.get(option_key)
        if isinstance(option, bool):
            return option
        if option in (None, ""):
            return default
        return str(option).strip().lower() in ("1", "true", "yes", "on")

    cfg = Config(
        port=_int("PORT", "port", 8101),
        db_path=_text("DB_PATH", "db_path", str(BASE_DIR / "data" / "recipes.db")),
        static_dir=_text(
            "STATIC_DIR", "static_dir", str(BASE_DIR.parent / "frontend" / "dist")
        ),
        media_dir=_text("MEDIA_DIR", "media_dir", str(BASE_DIR / "data" / "media")),
        cors_origins=_env_list("CORS_ORIGINS"),
        frame_ancestors=_env_list("FRAME_ANCESTORS") or ("*",),
        feature_pantry=_flag("FEATURE_PANTRY", "feature_pantry"),
        pantry_expiring_days=_int("PANTRY_EXPIRING_DAYS", "pantry_expiring_days", 3),
        pantry_source_url=_text("PANTRY_SOURCE_URL", "pantry_source_url", ""),
        pantry_source_timeout=_env_float("PANTRY_SOURCE_TIMEOUT", 3.0),
        pantry_cache_seconds=_int("PANTRY_CACHE_SECONDS", "pantry_cache_seconds", 60),
        pantry_staples=_env_list("PANTRY_STAPLES")
        or _split_list(_text("PANTRY_STAPLES", "pantry_staples", ""))
        or pantry_source.DEFAULT_STAPLES,
    )
    if not 0 <= cfg.port <= 65535:
        raise ConfigError(f"PORT 超出范围：{cfg.port}")
    if not 0 <= cfg.pantry_expiring_days <= 60:
        raise ConfigError(f"PANTRY_EXPIRING_DAYS 应在 0 到 60 之间：{cfg.pantry_expiring_days}")
    if not 0.5 <= cfg.pantry_source_timeout <= 30:
        raise ConfigError(
            f"PANTRY_SOURCE_TIMEOUT 应在 0.5 到 30 秒之间：{cfg.pantry_source_timeout}"
        )
    if not 0 <= cfg.pantry_cache_seconds <= 3600:
        raise ConfigError(
            f"PANTRY_CACHE_SECONDS 应在 0 到 3600 之间：{cfg.pantry_cache_seconds}"
        )
    return cfg
