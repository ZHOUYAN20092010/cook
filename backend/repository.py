"""
仓储层：只写 SQL，只回数据，不抛业务错误。

COLUMNS 是可写字段白名单：service 的清洗结果、INSERT / UPDATE 都按它来，
漏掉一个字段就会出现「能插进去但改不动」的怪事。
"""

from __future__ import annotations

import sqlite3
from typing import Any

COLUMNS: tuple[str, ...] = (
    "title",
    "category",
    "tags",
    "servings",
    "prep_minutes",
    "cook_minutes",
    "ingredients",
    "steps",
    "note",
    "image",
    "favorite",
    "is_bake",
    "bake_tin",
    "bake_temp_c",
    "bake_minutes",
)

# 附带做菜次数，避免列表页 N+1 查询。
RECIPE_SELECT = """
SELECT r.*, (SELECT COUNT(*) FROM cook_logs l WHERE l.recipe_id = r.id) AS cook_count
FROM recipes r
"""


def list_recipes(
    conn: sqlite3.Connection,
    q: str = "",
    category: str = "",
    tag: str = "",
    favorite: bool = False,
    cooked: str = "",
    bake: str = "",
) -> list[dict[str, Any]]:
    """按关键词 / 分类 / 标签 / 收藏 / 是否做过 / 是否烘焙筛选，最近更新的排前面。

    bake 是模块筛选：yes = 只要烘焙，no = 只要普通食谱，空 = 全部
    （日历、贴纸墙、能做啥用「全部」，两个入口各自的列表各用 yes / no）。
    """
    clauses: list[str] = []
    args: list[Any] = []
    if bake == "yes":
        clauses.append("r.is_bake = 1")
    elif bake == "no":
        clauses.append("r.is_bake = 0")
    if q:
        clauses.append("(r.title LIKE ? OR r.ingredients LIKE ? OR r.tags LIKE ?)")
        args.extend([f"%{q}%"] * 3)
    if category:
        clauses.append("r.category = ?")
        args.append(category)
    if tag:
        # tags 存 "早餐,快手"；前后补逗号，避免「鸡」命中「鸡蛋」。
        clauses.append("(',' || r.tags || ',') LIKE ?")
        args.append(f"%,{tag},%")
    if favorite:
        clauses.append("r.favorite = 1")
    if cooked == "yes":
        clauses.append("EXISTS (SELECT 1 FROM cook_logs l WHERE l.recipe_id = r.id)")
    elif cooked == "no":
        clauses.append("NOT EXISTS (SELECT 1 FROM cook_logs l WHERE l.recipe_id = r.id)")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = conn.execute(
        f"{RECIPE_SELECT}{where} ORDER BY r.updated_at DESC, r.id DESC", args
    ).fetchall()
    return [dict(row) for row in rows]


def get_recipe(conn: sqlite3.Connection, recipe_id: int) -> dict[str, Any] | None:
    row = conn.execute(f"{RECIPE_SELECT} WHERE r.id = ?", (recipe_id,)).fetchone()
    return dict(row) if row else None


def insert_recipe(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    names = ", ".join(COLUMNS + ("created_at", "updated_at"))
    marks = ", ".join("?" for _ in range(len(COLUMNS) + 2))
    values = [data[key] for key in COLUMNS + ("created_at", "updated_at")]
    cur = conn.execute(
        f"INSERT INTO recipes ({names}) VALUES ({marks})", values
    )
    return get_recipe(conn, int(cur.lastrowid))  # type: ignore[return-value]


def update_recipe(
    conn: sqlite3.Connection,
    recipe_id: int,
    fields: dict[str, Any],
    updated_at: str,
) -> dict[str, Any] | None:
    if not fields:
        return get_recipe(conn, recipe_id)
    sets = ", ".join(f"{key} = ?" for key in fields)
    conn.execute(
        f"UPDATE recipes SET {sets}, updated_at = ? WHERE id = ?",
        [*fields.values(), updated_at, recipe_id],
    )
    return get_recipe(conn, recipe_id)


def delete_recipe(conn: sqlite3.Connection, recipe_id: int) -> bool:
    cur = conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    return cur.rowcount > 0


def list_categories(conn: sqlite3.Connection, bake: str = "") -> list[dict[str, Any]]:
    """分类候选及数量；bake 口径和 list_recipes 一致，烘焙页只看烘焙的分类。"""
    clause = "category <> ''"
    if bake == "yes":
        clause += " AND is_bake = 1"
    elif bake == "no":
        clause += " AND is_bake = 0"
    rows = conn.execute(
        f"SELECT category AS name, COUNT(*) AS count FROM recipes "
        f"WHERE {clause} GROUP BY category ORDER BY category"
    ).fetchall()
    return [dict(row) for row in rows]


def set_cover(conn: sqlite3.Connection, recipe_id: int, image: str, updated_at: str) -> None:
    conn.execute(
        "UPDATE recipes SET image = ?, updated_at = ? WHERE id = ?",
        (image, updated_at, recipe_id),
    )


def upsert_cook_log(
    conn: sqlite3.Connection, recipe_id: int, cooked_on: str, note: str, created_at: str
) -> dict[str, Any]:
    """同一天同一道菜只留一条；重复打卡就更新心得。"""
    existing = conn.execute(
        "SELECT * FROM cook_logs WHERE recipe_id = ? AND cooked_on = ?",
        (recipe_id, cooked_on),
    ).fetchone()
    if existing:
        # 空心得不覆盖已写的：首页「做了」是一键打卡，不该把详情页写的心得抹掉
        if note:
            conn.execute(
                "UPDATE cook_logs SET note = ? WHERE id = ?", (note, existing["id"])
            )
        row = conn.execute(
            "SELECT * FROM cook_logs WHERE id = ?", (existing["id"],)
        ).fetchone()
    else:
        cur = conn.execute(
            "INSERT INTO cook_logs (recipe_id, cooked_on, note, created_at) "
            "VALUES (?, ?, ?, ?)",
            (recipe_id, cooked_on, note, created_at),
        )
        row = conn.execute(
            "SELECT * FROM cook_logs WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(row)  # type: ignore[arg-type]


def list_cook_logs(conn: sqlite3.Connection, recipe_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM cook_logs WHERE recipe_id = ? ORDER BY cooked_on DESC, id DESC",
        (recipe_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def delete_cook_log(conn: sqlite3.Connection, log_id: int) -> bool:
    return conn.execute("DELETE FROM cook_logs WHERE id = ?", (log_id,)).rowcount > 0


def calendar(conn: sqlite3.Connection, start: str, end: str) -> list[dict[str, Any]]:
    """按天聚合某月的做菜记录，前端直接拿去画日历格子。"""
    rows = conn.execute(
        "SELECT l.cooked_on AS date, l.note, l.id AS log_id, "
        "r.id AS recipe_id, r.title, r.image, r.is_bake "
        "FROM cook_logs l JOIN recipes r ON r.id = l.recipe_id "
        "WHERE l.cooked_on >= ? AND l.cooked_on < ? "
        "ORDER BY l.cooked_on, l.id",
        (start, end),
    ).fetchall()
    days: dict[str, dict[str, Any]] = {}
    for row in rows:
        item = dict(row)
        date = item.pop("date")
        # SQLite 存 0/1，出参统一成布尔，和详情 / 列表口径一致
        item["is_bake"] = bool(item.get("is_bake"))
        day = days.setdefault(date, {"date": date, "count": 0, "items": []})
        day["count"] += 1
        day["items"].append(item)
    return [days[key] for key in sorted(days)]


def stats(conn: sqlite3.Connection) -> dict[str, int]:
    # 烘焙和食谱共用 recipes 表，但侧栏的「食谱 / 收藏 / 做过」只数非烘焙，
    # 和两个入口各自的列表口径保持一致；烘焙单独给 baking 计数。
    total = conn.execute(
        "SELECT COUNT(*) AS n FROM recipes WHERE is_bake = 0"
    ).fetchone()["n"]
    baking = conn.execute(
        "SELECT COUNT(*) AS n FROM recipes WHERE is_bake = 1"
    ).fetchone()["n"]
    favorites = conn.execute(
        "SELECT COUNT(*) AS n FROM recipes WHERE favorite = 1 AND is_bake = 0"
    ).fetchone()["n"]
    cooks = conn.execute("SELECT COUNT(*) AS n FROM cook_logs").fetchone()["n"]
    # 做过 / 没做过按「食谱道数」算（不是打卡次数），侧栏计数要的是几道菜
    cooked = conn.execute(
        "SELECT COUNT(DISTINCT l.recipe_id) AS n FROM cook_logs l "
        "JOIN recipes r ON r.id = l.recipe_id WHERE r.is_bake = 0"
    ).fetchone()["n"]
    coffee = conn.execute(
        "SELECT COUNT(*) AS n FROM drinks WHERE kind = 'coffee'"
    ).fetchone()["n"]
    cocktails = conn.execute(
        "SELECT COUNT(*) AS n FROM drinks WHERE kind = 'cocktail'"
    ).fetchone()["n"]
    return {
        "recipes": total,
        "baking": baking,
        "favorites": favorites,
        "cooks": cooks,
        "cooked": cooked,
        "uncooked": max(total - cooked, 0),
        "coffee": coffee,
        "cocktails": cocktails,
    }


# ---------------------------------------------------------------- 食材保管（预留）

PANTRY_COLUMNS: tuple[str, ...] = ("name", "amount", "location", "expires_on", "note")


def list_pantry(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """按到期日升序；没记保质期的排最后。剩下的天数由 service 算。"""
    rows = conn.execute(
        "SELECT * FROM pantry_items ORDER BY (expires_on = ''), expires_on, id"
    ).fetchall()
    return [dict(row) for row in rows]


def get_pantry_item(conn: sqlite3.Connection, item_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM pantry_items WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def insert_pantry_item(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    names = ", ".join(PANTRY_COLUMNS + ("created_at", "updated_at"))
    marks = ", ".join("?" for _ in range(len(PANTRY_COLUMNS) + 2))
    values = [data[key] for key in PANTRY_COLUMNS + ("created_at", "updated_at")]
    cur = conn.execute(f"INSERT INTO pantry_items ({names}) VALUES ({marks})", values)
    return get_pantry_item(conn, int(cur.lastrowid))  # type: ignore[return-value]


def update_pantry_item(
    conn: sqlite3.Connection,
    item_id: int,
    fields: dict[str, Any],
    updated_at: str,
) -> dict[str, Any] | None:
    if fields:
        sets = ", ".join(f"{key} = ?" for key in fields)
        conn.execute(
            f"UPDATE pantry_items SET {sets}, updated_at = ? WHERE id = ?",
            [*fields.values(), updated_at, item_id],
        )
    return get_pantry_item(conn, item_id)


def delete_pantry_item(conn: sqlite3.Connection, item_id: int) -> bool:
    return conn.execute("DELETE FROM pantry_items WHERE id = ?", (item_id,)).rowcount > 0


def recipe_index(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """反查用的轻量菜谱索引：只取匹配需要的字段，不带做法长文本。

    烘焙也在 recipes 里，所以「能做啥」天然会把蛋糕 / 面包算进来。
    """
    rows = conn.execute(
        "SELECT id, title, category, image, favorite, ingredients, is_bake FROM recipes "
        "ORDER BY updated_at DESC, id DESC"
    ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------- 咖啡 / 调酒
#
# 和 recipes 分开一张表：字段语义不同（粉水比 / 杯型 / 酒精度），硬塞进食谱
# 会让两边都别扭。kind 只是模块标记，真正的列都在下面，空值互不影响。

DRINK_FIELDS: tuple[str, ...] = (
    "title",
    "method",
    "beans",
    "roast",
    "grind",
    "dose_g",
    "water_g",
    "temp_c",
    "brew_seconds",
    "base",
    "ingredients",
    "glass",
    "ice",
    "garnish",
    "abv",
    "tags",
    "rating",
    "steps",
    "note",
    "image",
    "favorite",
    "is_bake",
    "bake_tin",
    "bake_temp_c",
    "bake_minutes",
)


def list_drinks(
    conn: sqlite3.Connection,
    kind: str = "",
    q: str = "",
    method: str = "",
    tag: str = "",
    favorite: bool = False,
) -> list[dict[str, Any]]:
    """按类型 / 关键词 / 做法 / 标签 / 收藏筛选，最近更新的排前面。"""
    clauses: list[str] = []
    args: list[Any] = []
    if kind:
        clauses.append("kind = ?")
        args.append(kind)
    if q:
        clauses.append(
            "(title LIKE ? OR method LIKE ? OR beans LIKE ? OR base LIKE ? "
            "OR ingredients LIKE ? OR tags LIKE ?)"
        )
        args.extend([f"%{q}%"] * 6)
    if method:
        clauses.append("method = ?")
        args.append(method)
    if tag:
        clauses.append("(',' || tags || ',') LIKE ?")
        args.append(f"%,{tag},%")
    if favorite:
        clauses.append("favorite = 1")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM drinks{where} ORDER BY updated_at DESC, id DESC", args
    ).fetchall()
    return [dict(row) for row in rows]


def get_drink(conn: sqlite3.Connection, drink_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM drinks WHERE id = ?", (drink_id,)).fetchone()
    return dict(row) if row else None


def insert_drink(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    names = ", ".join(("kind",) + DRINK_FIELDS + ("created_at", "updated_at"))
    marks = ", ".join("?" for _ in range(len(DRINK_FIELDS) + 3))
    values = [data["kind"]] + [data[key] for key in DRINK_FIELDS]
    values += [data["created_at"], data["updated_at"]]
    cur = conn.execute(f"INSERT INTO drinks ({names}) VALUES ({marks})", values)
    return get_drink(conn, int(cur.lastrowid))  # type: ignore[return-value]


def update_drink(
    conn: sqlite3.Connection,
    drink_id: int,
    fields: dict[str, Any],
    updated_at: str,
) -> dict[str, Any] | None:
    if fields:
        sets = ", ".join(f"{key} = ?" for key in fields)
        conn.execute(
            f"UPDATE drinks SET {sets}, updated_at = ? WHERE id = ?",
            [*fields.values(), updated_at, drink_id],
        )
    return get_drink(conn, drink_id)


def delete_drink(conn: sqlite3.Connection, drink_id: int) -> bool:
    return conn.execute("DELETE FROM drinks WHERE id = ?", (drink_id,)).rowcount > 0


def set_drink_cover(
    conn: sqlite3.Connection, drink_id: int, image: str, updated_at: str
) -> None:
    conn.execute(
        "UPDATE drinks SET image = ?, updated_at = ? WHERE id = ?",
        (image, updated_at, drink_id),
    )
