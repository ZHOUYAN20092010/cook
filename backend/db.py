"""
数据层基础：连接管理 + 建表。

沿用「屯屯鼠」的三条约定：
- 显式 contextmanager，不用 `with sqlite3.connect(...)`（那个不会关连接）；
- 全局串行锁 + WAL，避免 "database is locked"；
- 表结构只定义在这里，加字段先改 SCHEMA 再改 repository.COLUMNS。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Iterator

_LOCK = Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,                  -- 菜名，必填
    category      TEXT NOT NULL DEFAULT '',       -- 分类：家常菜 / 汤羹 / 甜品……
    tags          TEXT NOT NULL DEFAULT '',       -- 标签，逗号分隔；简单框架先用文本
    servings      INTEGER NOT NULL DEFAULT 0,     -- 份数，0 = 没填
    prep_minutes  INTEGER NOT NULL DEFAULT 0,     -- 准备时间（分钟）
    cook_minutes  INTEGER NOT NULL DEFAULT 0,     -- 烹饪时间（分钟）
    ingredients   TEXT NOT NULL DEFAULT '',       -- 食材，一行一样
    steps         TEXT NOT NULL DEFAULT '',       -- 做法，一行一步
    note          TEXT NOT NULL DEFAULT '',       -- 备注 / 心得
    image         TEXT NOT NULL DEFAULT '',       -- 封面：/media/xxx.jpg
    favorite      INTEGER NOT NULL DEFAULT 0,     -- 收藏，进贴纸墙
    created_at    TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_recipes_updated ON recipes(updated_at);
CREATE INDEX IF NOT EXISTS idx_recipes_category ON recipes(category);

-- 做菜日历：一天同一道菜只记一条，note 记这次的心得。
CREATE TABLE IF NOT EXISTS cook_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id  INTEGER NOT NULL,
    cooked_on  TEXT NOT NULL,                     -- YYYY-MM-DD
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_cook_logs_recipe_day ON cook_logs(recipe_id, cooked_on);
CREATE INDEX IF NOT EXISTS idx_cook_logs_day ON cook_logs(cooked_on);

-- 食材保管（预留模块，默认被 FEATURE_PANTRY 关在 API 层）。
-- 表一直建，开关只控制接口是否放行：打开开关不需要动库。
CREATE TABLE IF NOT EXISTS pantry_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,                  -- 食材名，反查靠它匹配 recipes.ingredients
    amount     TEXT NOT NULL DEFAULT '',       -- 数量文本，如 "500g" / "3 个"
    location   TEXT NOT NULL DEFAULT '',       -- 存放位置：冷藏 / 冷冻 / 常温
    expires_on TEXT NOT NULL DEFAULT '',       -- 保质期 YYYY-MM-DD，'' = 不记
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_pantry_expires ON pantry_items(expires_on);
"""

# 轻量迁移：只做加列，老库不用删库重建。
_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("recipes", "image", "TEXT NOT NULL DEFAULT ''"),
    ("recipes", "favorite", "INTEGER NOT NULL DEFAULT 0"),
)

# 引用新列的索引必须在补列之后建，老库才不会报 "no such column"。
_POST_MIGRATION_SQL = """
CREATE INDEX IF NOT EXISTS idx_recipes_favorite ON recipes(favorite);
"""


@contextmanager
def connect(db_path: str) -> Iterator[sqlite3.Connection]:
    """打开连接并保证关闭：正常退出 commit，异常 rollback。"""
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with _LOCK:
        conn = sqlite3.connect(str(target), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db(db_path: str) -> None:
    """启动时建表 + 补列。重复调用安全。"""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        for table, column, ddl in _MIGRATIONS:
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        conn.executescript(_POST_MIGRATION_SQL)
