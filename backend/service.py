"""
业务层：输入校验、标签口径、404 判断、时间汇总。

约定（和「屯屯鼠」一致）：
- 控制器不写业务，业务层不碰 HTTP；
- 不信任客户端，所有写入都过 _clean()；
- 时间只从 now_str() 取，别在各处写 datetime.now()。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import db
import pantry_source
import repository
from errors import ApiError

MAX_COVER_BYTES = 5 * 1024 * 1024
COVER_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

# 字段 → (中文名, 最大长度)
_TEXT_FIELDS: dict[str, tuple[str, int]] = {
    "title": ("菜名", 100),
    "category": ("分类", 40),
    "ingredients": ("食材", 4000),
    "steps": ("做法", 8000),
    "note": ("备注", 2000),
    "bake_tin": ("模具", 60),
}
# 字段 → (中文名, 最小值, 最大值)
_INT_FIELDS: dict[str, tuple[str, int, int]] = {
    "servings": ("份数", 0, 99),
    "prep_minutes": ("准备时间", 0, 1440),
    "cook_minutes": ("烹饪时间", 0, 1440),
    # 烘焙：0 表示没填，温度上限放宽到 500℃（个别烤箱/披萨），时间最多 24 小时
    "bake_temp_c": ("烘烤温度", 0, 500),
    "bake_minutes": ("烘烤时间", 0, 1440),
}
MAX_TAGS = 10
MAX_TAG_LEN = 24


def now_str() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _clean_tags(value: Any) -> str:
    """支持 "早餐,快手" 和 ["早餐", "快手"] 两种写法，统一存成逗号分隔。"""
    if isinstance(value, str):
        items: list[Any] = value.replace("，", ",").split(",")
    elif isinstance(value, list):
        items = value
    else:
        raise ApiError(400, "标签必须是文本或数组")
    tags: list[str] = []
    for item in items:
        if not isinstance(item, str):
            raise ApiError(400, "标签必须是文本")
        name = item.strip()
        if not name or name in tags:
            continue
        if len(name) > MAX_TAG_LEN:
            raise ApiError(400, f"单个标签不能超过 {MAX_TAG_LEN} 个字")
        tags.append(name)
        if len(tags) > MAX_TAGS:
            raise ApiError(400, f"最多只能打 {MAX_TAGS} 个标签")
    return ",".join(tags)


def _clean(payload: Any, *, partial: bool = False) -> dict[str, Any]:
    """清洗写请求。partial=True 时只处理传了的字段（用于 PATCH / PUT）。"""
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")

    # 烘焙用「点心名」提示更贴切；PATCH 不带 is_bake 时沿用菜名文案
    name_label = "点心名" if payload.get("is_bake") else "菜名"
    data: dict[str, Any] = {}
    for key, (label, limit) in _TEXT_FIELDS.items():
        if key not in payload:
            if key == "title" and not partial:
                raise ApiError(400, f"请填写{name_label}")
            continue
        raw = payload[key]
        value = "" if raw is None else raw
        if not isinstance(value, str):
            raise ApiError(400, f"{label}必须是文本")
        value = value.strip()
        if key == "title":
            label = name_label
            if not value:
                raise ApiError(400, f"{name_label}不能为空")
        if len(value) > limit:
            raise ApiError(400, f"{label}不能超过 {limit} 个字")
        data[key] = value

    for key, (label, low, high) in _INT_FIELDS.items():
        if key not in payload:
            continue
        raw = payload[key]
        if raw in (None, ""):
            value = 0
        elif isinstance(raw, bool) or not isinstance(raw, int):
            raise ApiError(400, f"{label}必须是整数")
        else:
            value = raw
        if not low <= value <= high:
            raise ApiError(400, f"{label}必须在 {low} 到 {high} 之间")
        data[key] = value

    if "tags" in payload:
        data["tags"] = _clean_tags(payload["tags"])

    if "favorite" in payload:
        raw = payload["favorite"]
        if isinstance(raw, bool):
            data["favorite"] = int(raw)
        elif raw in (0, 1) and not isinstance(raw, bool):
            data["favorite"] = int(raw)
        else:
            raise ApiError(400, "收藏状态必须是布尔值")

    if "is_bake" in payload:
        raw = payload["is_bake"]
        if isinstance(raw, bool):
            data["is_bake"] = int(raw)
        elif raw in (0, 1) and not isinstance(raw, bool):
            data["is_bake"] = int(raw)
        else:
            raise ApiError(400, "烘焙标记必须是布尔值")

    if not partial:
        # 新建时补齐所有可选字段，否则 repository 的 INSERT 会 KeyError
        for key in _INT_FIELDS:
            data.setdefault(key, 0)
        data.setdefault("tags", "")
        data.setdefault("favorite", 0)
        data.setdefault("is_bake", 0)
        data.setdefault("image", "")
        for key in ("category", "ingredients", "steps", "note", "bake_tin"):
            data.setdefault(key, "")
    return data


def _present(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """出参把 tags 从内部的逗号文本转成前端好用的数组。"""
    if row is None:
        return None
    result = dict(row)
    raw = result.pop("tags", "")
    result["tags"] = [item for item in raw.split(",") if item]
    result["favorite"] = bool(result.get("favorite", 0))
    result["is_bake"] = bool(result.get("is_bake", 0))
    return result


def list_recipes(
    cfg: Any,
    q: str = "",
    category: str = "",
    tag: str = "",
    favorite: bool = False,
    cooked: str = "",
    bake: str = "",
) -> list[dict[str, Any]]:
    q, category, tag = q.strip()[:100], category.strip()[:40], tag.strip()[:MAX_TAG_LEN]
    cooked = cooked if cooked in ("yes", "no") else ""
    bake = bake if bake in ("yes", "no") else ""
    with db.connect(cfg.db_path) as conn:
        rows = repository.list_recipes(
            conn,
            q=q,
            category=category,
            tag=tag,
            favorite=favorite,
            cooked=cooked,
            bake=bake,
        )
    return [item for row in rows if (item := _present(row)) is not None]


def get_recipe(cfg: Any, recipe_id: int) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        row = repository.get_recipe(conn, recipe_id)
    if row is None:
        raise ApiError(404, "食谱不存在")
    return _present(row)  # type: ignore[return-value]


def create_recipe(cfg: Any, payload: Any) -> dict[str, Any]:
    data = _clean(payload)
    stamp = now_str()
    data["created_at"] = stamp
    data["updated_at"] = stamp
    with db.connect(cfg.db_path) as conn:
        row = repository.insert_recipe(conn, data)
    return _present(row)  # type: ignore[return-value]


def update_recipe(cfg: Any, recipe_id: int, payload: Any) -> dict[str, Any]:
    data = _clean(payload, partial=True)
    with db.connect(cfg.db_path) as conn:
        if repository.get_recipe(conn, recipe_id) is None:
            raise ApiError(404, "食谱不存在")
        row = repository.update_recipe(conn, recipe_id, data, now_str())
    return _present(row)  # type: ignore[return-value]


def delete_recipe(cfg: Any, recipe_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        row = repository.get_recipe(conn, recipe_id)
        if row is None:
            raise ApiError(404, "食谱不存在")
        repository.delete_recipe(conn, recipe_id)
    # 数据库删成功后再清封面文件；文件删不掉也不影响数据一致性
    if row.get("image"):
        _unlink_media(cfg, row["image"])


def list_categories(cfg: Any, bake: str = "") -> list[dict[str, Any]]:
    bake = bake if bake in ("yes", "no") else ""
    with db.connect(cfg.db_path) as conn:
        return repository.list_categories(conn, bake=bake)


def _unlink_media(cfg: Any, image: str) -> None:
    name = image.rsplit("/", 1)[-1]
    if not name or "/" in name or name in (".", ".."):
        return
    try:
        (Path(cfg.media_dir) / name).unlink(missing_ok=True)
    except OSError:
        pass


def _write_cover_file(cfg: Any, content_type: str, content: bytes) -> tuple[str, Path]:
    """校验封面并落盘，返回（/media/xxx 相对路径, 磁盘路径）。"""
    extension = COVER_EXTENSIONS.get(content_type.split(";", 1)[0].strip().lower())
    if not extension:
        raise ApiError(400, "只支持 JPG / PNG / WebP / GIF 图片")
    if not content:
        raise ApiError(400, "图片内容为空")
    if len(content) > MAX_COVER_BYTES:
        raise ApiError(400, "图片不能超过 5MB")

    name = f"{uuid.uuid4().hex}{extension}"
    target = Path(cfg.media_dir)
    target.mkdir(parents=True, exist_ok=True)
    path = target / name
    path.write_bytes(content)
    return f"/media/{name}", path


def save_cover(cfg: Any, recipe_id: int, content_type: str, content: bytes) -> str:
    """校验并保存封面图，返回 /media/xxx 形式的相对路径。"""
    image, path = _write_cover_file(cfg, content_type, content)
    old_image = ""
    try:
        with db.connect(cfg.db_path) as conn:
            row = repository.get_recipe(conn, recipe_id)
            if row is None:
                raise ApiError(404, "食谱不存在")
            old_image = row.get("image", "")
            repository.set_cover(conn, recipe_id, image, now_str())
    except Exception:
        path.unlink(missing_ok=True)
        raise

    # 换封面后清掉旧文件，避免媒体目录一直涨
    if old_image:
        _unlink_media(cfg, old_image)
    return image


def _valid_day(value: Any) -> str:
    if not isinstance(value, str):
        raise ApiError(400, "日期必须是 YYYY-MM-DD")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ApiError(400, "日期格式应为 YYYY-MM-DD") from exc
    return parsed.isoformat()


def add_cook_log(cfg: Any, recipe_id: int, cooked_on: Any, note: Any = "") -> dict[str, Any]:
    day = _valid_day(cooked_on)
    text = "" if note is None else note
    if not isinstance(text, str) or len(text) > 500:
        raise ApiError(400, "心得不能超过 500 个字")
    with db.connect(cfg.db_path) as conn:
        if repository.get_recipe(conn, recipe_id) is None:
            raise ApiError(404, "食谱不存在")
        return repository.upsert_cook_log(
            conn, recipe_id, day, text.strip(), now_str()
        )


def list_cook_logs(cfg: Any, recipe_id: int) -> list[dict[str, Any]]:
    with db.connect(cfg.db_path) as conn:
        if repository.get_recipe(conn, recipe_id) is None:
            raise ApiError(404, "食谱不存在")
        return repository.list_cook_logs(conn, recipe_id)


def delete_cook_log(cfg: Any, log_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        if not repository.delete_cook_log(conn, log_id):
            raise ApiError(404, "记录不存在")


def calendar(cfg: Any, month: Any) -> dict[str, Any]:
    if not isinstance(month, str):
        raise ApiError(400, "月份格式应为 YYYY-MM")
    try:
        first = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    except ValueError as exc:
        raise ApiError(400, "月份格式应为 YYYY-MM") from exc
    next_month = (
        first.replace(year=first.year + 1, month=1)
        if first.month == 12
        else first.replace(month=first.month + 1)
    )
    with db.connect(cfg.db_path) as conn:
        days = repository.calendar(conn, first.isoformat(), next_month.isoformat())
    return {"month": month, "days": days}


def stats(cfg: Any) -> dict[str, int]:
    with db.connect(cfg.db_path) as conn:
        return repository.stats(conn)


# ----------------------------------------------------- 食材保管（预留，默认关闭）
#
# 这块是给「临期食材反查能做的菜」留的骨架：接口和数据结构先定死，
# 前端入口等 FEATURE_PANTRY=1 再开。开关只拦 HTTP，业务函数照常可测。

# 字段 → (中文名, 最大长度)
_PANTRY_TEXT_FIELDS: dict[str, tuple[str, int]] = {
    "name": ("食材名", 40),
    "amount": ("数量", 40),
    "location": ("存放位置", 20),
    "note": ("备注", 200),
}
PANTRY_STATUS_EXPIRED = pantry_source.PANTRY_STATUS_EXPIRED
PANTRY_STATUS_EXPIRING = pantry_source.PANTRY_STATUS_EXPIRING
PANTRY_STATUS_FRESH = pantry_source.PANTRY_STATUS_FRESH
PANTRY_STATUS_UNKNOWN = pantry_source.PANTRY_STATUS_UNKNOWN


def features(cfg: Any) -> dict[str, Any]:
    """前端据此决定要不要显示「食材保管」入口，不用猜。"""
    return {
        "pantry": cfg.feature_pantry,
        "pantry_expiring_days": cfg.pantry_expiring_days,
    }


def _clean_pantry(payload: Any, *, partial: bool = False) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")

    data: dict[str, Any] = {}
    for key, (label, limit) in _PANTRY_TEXT_FIELDS.items():
        if key not in payload:
            if key == "name" and not partial:
                raise ApiError(400, "请填写食材名")
            continue
        raw = payload[key]
        value = "" if raw is None else raw
        if not isinstance(value, str):
            raise ApiError(400, f"{label}必须是文本")
        value = value.strip()
        if key == "name" and not value:
            raise ApiError(400, "食材名不能为空")
        if len(value) > limit:
            raise ApiError(400, f"{label}不能超过 {limit} 个字")
        data[key] = value

    if "expires_on" in payload:
        raw = payload["expires_on"]
        # 空字符串 = 不记保质期，由前端「不填」产生
        data["expires_on"] = "" if raw in (None, "") else _valid_day(raw)

    if not partial:
        # 新建时补齐可选字段，否则 repository 的 INSERT 会 KeyError
        for key in _PANTRY_TEXT_FIELDS:
            data.setdefault(key, "")
        data.setdefault("expires_on", "")
    return data


def _present_pantry(row: dict[str, Any], today: date, expiring_days: int) -> dict[str, Any]:
    """补 days_left / status：<0 过期，0..阈值 临期，其余新鲜，无日期 unknown。"""
    item = dict(row)
    days_left: int | None = None
    expires_on = item.get("expires_on", "")
    if expires_on:
        try:
            days_left = (date.fromisoformat(expires_on) - today).days
        except ValueError:
            days_left = None
    item["days_left"] = days_left
    if days_left is None:
        item["status"] = PANTRY_STATUS_UNKNOWN
    elif days_left < 0:
        item["status"] = PANTRY_STATUS_EXPIRED
    elif days_left <= expiring_days:
        item["status"] = PANTRY_STATUS_EXPIRING
    else:
        item["status"] = PANTRY_STATUS_FRESH
    return item


def list_pantry(cfg: Any) -> list[dict[str, Any]]:
    today = date.today()
    with db.connect(cfg.db_path) as conn:
        rows = repository.list_pantry(conn)
    return [_present_pantry(row, today, cfg.pantry_expiring_days) for row in rows]


def get_pantry_item(cfg: Any, item_id: int) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        row = repository.get_pantry_item(conn, item_id)
    if row is None:
        raise ApiError(404, "食材不存在")
    return _present_pantry(row, date.today(), cfg.pantry_expiring_days)


def create_pantry_item(cfg: Any, payload: Any) -> dict[str, Any]:
    data = _clean_pantry(payload)
    stamp = now_str()
    data["created_at"] = stamp
    data["updated_at"] = stamp
    with db.connect(cfg.db_path) as conn:
        row = repository.insert_pantry_item(conn, data)
    return _present_pantry(row, date.today(), cfg.pantry_expiring_days)


def update_pantry_item(cfg: Any, item_id: int, payload: Any) -> dict[str, Any]:
    data = _clean_pantry(payload, partial=True)
    with db.connect(cfg.db_path) as conn:
        if repository.get_pantry_item(conn, item_id) is None:
            raise ApiError(404, "食材不存在")
        row = repository.update_pantry_item(conn, item_id, data, now_str())
    return _present_pantry(row, date.today(), cfg.pantry_expiring_days)  # type: ignore[arg-type]


def delete_pantry_item(cfg: Any, item_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        if not repository.delete_pantry_item(conn, item_id):
            raise ApiError(404, "食材不存在")


def pantry_suggestions(cfg: Any, days: Any = None, limit: int = 20) -> dict[str, Any]:
    """临期食材 → 能做的菜。

    匹配口径（简单版，够用就好）：
    - 只拿「已过期 / 临期」的食材去命中 recipes.ingredients 的文本；
    - 命中的食材种类数就是 score，越多越靠前；
    - 若某行食材在库里完全找不到，记进 missing，方便看还差几样。
    注意短名会误命中（「盐」能命中「盐焗鸡」），以后要准就上食材字典表。
    """
    horizon = cfg.pantry_expiring_days if days in (None, "") else days
    if isinstance(horizon, bool) or not isinstance(horizon, int):
        raise ApiError(400, "临期天数必须是整数")
    if not 0 <= horizon <= 60:
        raise ApiError(400, "临期天数应在 0 到 60 之间")
    limit = max(1, min(int(limit), 50))

    today = date.today()
    with db.connect(cfg.db_path) as conn:
        items = [
            _present_pantry(row, today, cfg.pantry_expiring_days)
            for row in repository.list_pantry(conn)
        ]
        recipes = repository.recipe_index(conn)

    expiring = [
        item
        for item in items
        if item["days_left"] is not None and item["days_left"] <= horizon
    ]
    # 去重保序：同一食材存了两条也只算一次
    expiring_names = list(dict.fromkeys(i["name"] for i in expiring if i["name"]))
    stocked_names = list(dict.fromkeys(i["name"] for i in items if i["name"]))

    suggestions: list[dict[str, Any]] = []
    for recipe in recipes:
        text = (recipe.get("ingredients") or "").lower()
        if not text:
            continue
        matched = [name for name in expiring_names if name.lower() in text]
        if not matched:
            continue
        lines = [line.strip() for line in recipe["ingredients"].splitlines() if line.strip()]
        missing = [
            line
            for line in lines
            if not any(name.lower() in line.lower() for name in stocked_names)
        ]
        suggestions.append(
            {
                "recipe_id": recipe["id"],
                "title": recipe["title"],
                "category": recipe["category"],
                "image": recipe["image"],
                "favorite": bool(recipe["favorite"]),
                "matched": matched,
                "score": len(matched),
                "missing": missing[:10],
            }
        )

    # 先看用掉几样临期，再看待补食材少的，最后按菜名稳定排序
    suggestions.sort(key=lambda x: (-x["score"], len(x["missing"]), x["title"]))
    return {
        "today": today.isoformat(),
        "days": horizon,
        "items": expiring,
        "suggestions": suggestions[:limit],
    }


# ------------------------------------------------- 联动「屯屯鼠」：能做啥
#
# 和上面的本地 pantry 不是一回事：
# - 本地 pantry 是食记自己维护的一张表（FEATURE_PANTRY 开关）；
# - 这里读的是「屯屯鼠」加载项的在库清单，只读、带缓存、连不上就降级。
# 两条路最终归一成同一种 item 形状，匹配算法只认形状、不认来源。


def _horizon(cfg: Any, days: Any) -> int:
    """临期天数：不传用配置值，非法值明确报 400。"""
    if days in (None, ""):
        return cfg.pantry_expiring_days
    if isinstance(days, bool) or not isinstance(days, int):
        raise ApiError(400, "临期天数必须是整数")
    if not 0 <= days <= 60:
        raise ApiError(400, "临期天数应在 0 到 60 之间")
    return days


def _local_stock(cfg: Any, today: date) -> list[dict[str, Any]]:
    """屯屯鼠连不上时退回本地表；模块没启用就是空列表，页面显示「未连接」。"""
    if not cfg.feature_pantry:
        return []
    with db.connect(cfg.db_path) as conn:
        rows = repository.list_pantry(conn)
    items: list[dict[str, Any]] = []
    for row in rows:
        item = _present_pantry(row, today, cfg.pantry_expiring_days)
        items.append(
            {
                "id": item.get("id"),
                "name": item["name"],
                # 本地表没有食材维度：留空，前端会退回显示商品名
                "ingredient": "",
                "ingredient_kind": "",
                "ingredient_aliases": [],
                "amount": item.get("amount", ""),
                "location": item.get("location", ""),
                "category": "",
                "image": "",
                "expires_on": item.get("expires_on", ""),
                "days_left": item.get("days_left"),
                "status": item.get("status", PANTRY_STATUS_UNKNOWN),
            }
        )
    return items


async def _stock_snapshot(
    cfg: Any, today: date, *, refresh: bool = False
) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    """取库存，返回 (条目, 数据源快照, 来源标记)。

    来源标记给前端区分文案：屯屯鼠 / 本地表 / 都没有。
    refresh=True 时无视 TTL（页面上的刷新按钮用它）。
    """
    snap = await pantry_source.snapshot(cfg, force=refresh)
    if snap["ok"]:
        return snap["items"], snap, "tuntunshu"
    local = _local_stock(cfg, today)
    return local, snap, "local" if local else "none"


def _source_payload(snap: dict[str, Any], origin: str) -> dict[str, Any]:
    return {
        "origin": origin,
        "configured": bool(snap.get("url")),
        "ok": bool(snap.get("ok")),
        "url": snap.get("url", ""),
        "error": snap.get("error", ""),
        "count": snap.get("count", 0),
        "cached": bool(snap.get("cached")),
        "fetched_at": snap.get("fetched_at", ""),
    }


async def kitchen_source(cfg: Any) -> dict[str, Any]:
    """数据源连通性：只探一次，给页面顶部那条状态用。"""
    snap = await pantry_source.snapshot(cfg)
    payload = _source_payload(snap, "tuntunshu" if snap["ok"] else "none")
    payload["expiring_days"] = cfg.pantry_expiring_days
    return payload


async def kitchen_plan(
    cfg: Any, days: Any = None, limit: Any = 40, refresh: bool = False
) -> dict[str, Any]:
    """全量分析：哪些菜现在就能做、哪些只差一两样、哪些能用掉临期食材。

    每次请求都拿缓存快照，不会把屯屯鼠当数据库打；缓存过期或 refresh=True 才真去连。
    """
    horizon = _horizon(cfg, days)
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ApiError(400, "条数必须是整数")
    limit = max(1, min(limit, 200))

    today = date.today()
    stock, snap, origin = await _stock_snapshot(cfg, today, refresh=refresh)
    with db.connect(cfg.db_path) as conn:
        recipes = repository.recipe_index(conn)

    analysed = pantry_source.analyze(recipes, stock, cfg.pantry_staples, horizon)
    # 临期（还没过期）才进推荐；已过期的单列，只提示处理，不参与「能做啥」
    expiring = [
        item
        for item in stock
        if item["days_left"] is not None and 0 <= item["days_left"] <= horizon
    ]
    # 同一食材可能有多条批次（三盒牛奶三个日期），横滑条只按**食材**留最早到期的那条，
    # 否则「鸡蛋」会连着出现三遍（不同品牌），看着像列表坏了。
    # 没挂食材的旧数据退回商品名，行为跟以前一致。
    expiring_unique: list[dict[str, Any]] = []
    seen_labels: set[str] = set()
    for item in expiring:
        key = pantry_source.label(item)
        if key in seen_labels:
            continue
        seen_labels.add(key)
        expiring_unique.append(item)

    expired = [
        item for item in stock if item["days_left"] is not None and item["days_left"] < 0
    ]
    # 没挂食材的在库商品：食记只能按商品名猜，准确度会打折，页面上提示一句。
    # 本地表本来就没有这个维度，不算「未归类」，不然每次降级都提示一堆。
    untagged = (
        sum(1 for item in stock if not item.get("ingredient"))
        if origin == "tuntunshu"
        else 0
    )
    return {
        "source": _source_payload(snap, origin),
        "today": today.isoformat(),
        "days": horizon,
        "stock": stock,
        "expiring": expiring_unique,
        "expired": expired,
        "expiring_names": [pantry_source.label(item) for item in expiring_unique],
        "untagged": untagged,
        "summary": analysed["summary"],
        "recipes": analysed["recipes"][:limit],
    }


async def kitchen_recipe(cfg: Any, recipe_id: int, days: Any = None) -> dict[str, Any]:
    """单道菜的备料情况：详情页顶部的「材料齐了 / 还缺几样」。"""
    horizon = _horizon(cfg, days)
    with db.connect(cfg.db_path) as conn:
        row = repository.get_recipe(conn, recipe_id)
    if row is None:
        raise ApiError(404, "食谱不存在")

    stock, snap, origin = await _stock_snapshot(cfg, date.today())
    analysed = pantry_source.analyze([row], stock, cfg.pantry_staples, horizon)
    return {
        "recipe": analysed["recipes"][0],
        "source": _source_payload(snap, origin),
        "days": horizon,
    }


# ---------------------------------------------------------------- 咖啡 / 调酒
#
# 两个模块共用一张 drinks 表和一组 CRUD，靠 kind 区分：
# - coffee：method（冲煮方式）+ 萃取参数（豆子 / 烘焙 / 研磨 / 粉量 / 水量 / 水温 / 时间）；
# - cocktail：method（调法）+ 配方（基酒 / 配方行 / 杯型 / 冰 / 装饰 / 酒精度）。
# 校验按 kind 给不同提示，但字段本身两类都收，前端只展示对应的那组。

DRINK_KINDS = ("coffee", "cocktail")
DRINK_KIND_LABELS = {"coffee": "咖啡", "cocktail": "调酒"}
_DRINK_NAME_LABELS = {"coffee": "咖啡名", "cocktail": "酒名"}

_DRINK_TEXT_FIELDS: dict[str, tuple[str, int]] = {
    "title": ("名称", 100),
    "method": ("做法", 40),
    "beans": ("豆子", 200),
    "roast": ("烘焙度", 20),
    "grind": ("研磨度", 60),
    "base": ("基酒", 80),
    "ingredients": ("配方", 4000),
    "glass": ("杯型", 40),
    "ice": ("冰", 40),
    "garnish": ("装饰", 80),
    "steps": ("做法步骤", 8000),
    "note": ("备注", 2000),
}
# 字段 → (中文名, 最小值, 最大值)
_DRINK_FLOAT_FIELDS: dict[str, tuple[str, float, float]] = {
    "dose_g": ("粉量", 0, 5000),
    "water_g": ("水量", 0, 10000),
    "abv": ("酒精度", 0, 100),
}
_DRINK_INT_FIELDS: dict[str, tuple[str, int, int]] = {
    "temp_c": ("水温", 0, 100),
    "brew_seconds": ("萃取时间", 0, 86400),
    "rating": ("评分", 0, 5),
}
_DRINK_DEFAULT_TEXT = ("method", "beans", "roast", "grind", "base", "ingredients",
                       "glass", "ice", "garnish", "steps", "note")


def _valid_drink_kind(value: Any) -> str:
    kind = value.strip() if isinstance(value, str) else ""
    if kind not in DRINK_KINDS:
        raise ApiError(400, "类型必须是 coffee 或 cocktail")
    return kind


def _clean_drink(payload: Any, *, partial: bool = False, kind: str = "") -> dict[str, Any]:
    """清洗咖啡 / 调酒写请求；partial=True 用于 PUT / PATCH。"""
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    if not partial:
        kind = _valid_drink_kind(payload.get("kind"))
    name_label = _DRINK_NAME_LABELS.get(kind, "名称")

    data: dict[str, Any] = {}
    for key, (label, limit) in _DRINK_TEXT_FIELDS.items():
        if key not in payload:
            if key == "title" and not partial:
                raise ApiError(400, f"请填写{name_label}")
            continue
        raw = payload[key]
        value = "" if raw is None else raw
        if not isinstance(value, str):
            raise ApiError(400, f"{label}必须是文本")
        value = value.strip()
        if key == "title":
            if not value:
                raise ApiError(400, f"{name_label}不能为空")
            label = name_label
        if len(value) > limit:
            raise ApiError(400, f"{label}不能超过 {limit} 个字")
        data[key] = value

    for key, (label, low, high) in _DRINK_FLOAT_FIELDS.items():
        if key not in payload:
            continue
        raw = payload[key]
        if raw in (None, ""):
            value_f = 0.0
        elif isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ApiError(400, f"{label}必须是数字")
        else:
            value_f = round(float(raw), 1)
        if not low <= value_f <= high:
            raise ApiError(400, f"{label}必须在 {low:g} 到 {high:g} 之间")
        data[key] = value_f

    for key, (label, low, high) in _DRINK_INT_FIELDS.items():
        if key not in payload:
            continue
        raw = payload[key]
        if raw in (None, ""):
            value_i = 0
        elif isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ApiError(400, f"{label}必须是整数")
        elif isinstance(raw, float) and not raw.is_integer():
            raise ApiError(400, f"{label}必须是整数")
        else:
            value_i = int(raw)
        if not low <= value_i <= high:
            raise ApiError(400, f"{label}必须在 {low} 到 {high} 之间")
        data[key] = value_i

    if "tags" in payload:
        data["tags"] = _clean_tags(payload["tags"])

    if "favorite" in payload:
        raw = payload["favorite"]
        if isinstance(raw, bool):
            data["favorite"] = int(raw)
        elif raw in (0, 1) and not isinstance(raw, bool):
            data["favorite"] = int(raw)
        else:
            raise ApiError(400, "收藏状态必须是布尔值")

    if not partial:
        for key in _DRINK_DEFAULT_TEXT:
            data.setdefault(key, "")
        for key in _DRINK_FLOAT_FIELDS:
            data.setdefault(key, 0.0)
        for key in _DRINK_INT_FIELDS:
            data.setdefault(key, 0)
        data.setdefault("tags", "")
        data.setdefault("favorite", 0)
        data.setdefault("image", "")
    return data


def _present_drink(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    result = dict(row)
    raw_tags = result.pop("tags", "")
    result["tags"] = [item for item in raw_tags.split(",") if item]
    result["favorite"] = bool(result.get("favorite", 0))
    result["kind"] = result.get("kind", "coffee")
    dose = float(result.get("dose_g") or 0)
    water = float(result.get("water_g") or 0)
    # 咖啡顺手算好粉水比（1:x），前端直接显示，不用两边各算一遍
    result["ratio"] = round(water / dose, 1) if result["kind"] == "coffee" and dose > 0 and water > 0 else 0
    return result


def list_drinks(
    cfg: Any,
    kind: str = "",
    q: str = "",
    method: str = "",
    tag: str = "",
    favorite: bool = False,
) -> list[dict[str, Any]]:
    kind = kind.strip()[:20]
    if kind:
        _valid_drink_kind(kind)
    q, method, tag = q.strip()[:100], method.strip()[:40], tag.strip()[:MAX_TAG_LEN]
    with db.connect(cfg.db_path) as conn:
        rows = repository.list_drinks(
            conn, kind=kind, q=q, method=method, tag=tag, favorite=favorite
        )
    return [item for row in rows if (item := _present_drink(row)) is not None]


def get_drink(cfg: Any, drink_id: int) -> dict[str, Any]:
    with db.connect(cfg.db_path) as conn:
        row = repository.get_drink(conn, drink_id)
    if row is None:
        raise ApiError(404, "配方不存在")
    return _present_drink(row)  # type: ignore[return-value]


def create_drink(cfg: Any, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    kind = _valid_drink_kind(payload.get("kind"))
    data = _clean_drink(payload, kind=kind)
    stamp = now_str()
    data["kind"] = kind
    data["created_at"] = stamp
    data["updated_at"] = stamp
    with db.connect(cfg.db_path) as conn:
        row = repository.insert_drink(conn, data)
    return _present_drink(row)  # type: ignore[return-value]


def update_drink(cfg: Any, drink_id: int, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    with db.connect(cfg.db_path) as conn:
        existing = repository.get_drink(conn, drink_id)
        if existing is None:
            raise ApiError(404, "配方不存在")
        if "kind" in payload and payload["kind"] != existing["kind"]:
            raise ApiError(400, "不能修改配方类型")
        data = _clean_drink(payload, partial=True, kind=existing["kind"])
        row = repository.update_drink(conn, drink_id, data, now_str())
    return _present_drink(row)  # type: ignore[return-value]


def delete_drink(cfg: Any, drink_id: int) -> None:
    with db.connect(cfg.db_path) as conn:
        row = repository.get_drink(conn, drink_id)
        if row is None:
            raise ApiError(404, "配方不存在")
        repository.delete_drink(conn, drink_id)
    if row.get("image"):
        _unlink_media(cfg, row["image"])


def save_drink_cover(cfg: Any, drink_id: int, content_type: str, content: bytes) -> str:
    """咖啡 / 调酒封面：和食谱封面走同一套落盘与清理逻辑。"""
    image, path = _write_cover_file(cfg, content_type, content)
    old_image = ""
    try:
        with db.connect(cfg.db_path) as conn:
            row = repository.get_drink(conn, drink_id)
            if row is None:
                raise ApiError(404, "配方不存在")
            old_image = row.get("image", "")
            repository.set_drink_cover(conn, drink_id, image, now_str())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    if old_image:
        _unlink_media(cfg, old_image)
    return image
