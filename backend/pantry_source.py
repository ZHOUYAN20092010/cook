"""
「屯屯鼠」联动：把屯屯鼠里的在库食材，变成食谱的备料判断。

为什么走 HTTP 不读库
--------------------
两个 App 是两个 HA 加载项，各自一个容器、各自的数据卷，文件系统不互通；
屯屯鼠的 `GET /api/items?filter=active` 已经是稳定契约，读接口比猜库文件路径稳。

三条硬约定
----------
1. **失败绝不冒泡成 500**：拉不到就返回 ok=False + error，页面降级成「未连接」，
   食谱的增删改查完全不受影响——这是两个 App 解耦的前提。
2. **进程内 TTL 缓存 + 并发合并**：翻一次「能做啥」不该打屯屯鼠好几次；
   屯屯鼠没启动时也能立刻拿到上一次的降级结果，而不是每点一次卡 3 秒。
3. **不写对方的库**：只读。要做「做菜后自动扣库存」是下一步的事，
   需要屯屯鼠提供出库接口，别在这边直接改人家的 SQLite。

匹配口径（2026-12 起改为「食材字典优先」）
------------------------------------------
屯屯鼠新增了一张**食材表**（鸡蛋 / 白菜 / 番茄…），商品和批次上挂一个。
匹配变成三层，优先级从高到低：

1. **食材正名**：批次的 `ingredient` 和配料行完全相等；
2. **食材别名**：食材表里维护的别名（「西红柿」→「番茄」）；
3. **商品名兜底**：没挂食材的旧数据才拿批次名去比，规则和以前一样——
   完全相等算命中；短名（≥2 字）被长名包含也算命中，
   这样「番茄」能吃到库存里的「小番茄」「番茄（散装）」；
   单字（盐、糖、葱）只做完全相等，避免「鸡」命中「鸡蛋」这种灾难。

高优先级先比，同一层里再按 FEFO 挑批次。这样既有食品字典带来的准确
（西红柿/番茄不再各写一边），也不至于让用户升级后没挂食材的库存直接失效。

常备调味料（盐、油、生抽、葱姜蒜、酱类……）仍然不计入缺料，
否则每道菜都「缺 3 样」，判断就失去意义了。
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from datetime import date
from typing import Any, Iterable

import aiohttp

# ---------------------------------------------------------------------------
# 状态口径：和前端 / 现有本地 pantry 模块共用同一组字符串
# ---------------------------------------------------------------------------

PANTRY_STATUS_EXPIRED = "expired"
PANTRY_STATUS_EXPIRING = "expiring"
PANTRY_STATUS_FRESH = "fresh"
PANTRY_STATUS_UNKNOWN = "unknown"

#: 屯屯鼠默认监听的应用端口（config.yaml 里 8100/tcp）
DEFAULT_PORT = 8100

#: 候选地址：HA 加载项同网络下按容器名 / 主机名找，本地开发退回 127.0.0.1。
#: 仓库版加载项的完整 slug 是 <仓库ID>_tuntunshu（仓库地址末尾带 / 或 .git 都会换 ID），
#: 这里放最常见的仓库 ID 7690fdd8，并在运行时再向 Supervisor 查一次已安装列表兜底。
_CANDIDATE_HOSTS: tuple[str, ...] = (
    # GitHub 仓库版：https://github.com/ZHOUYAN20092010/Guoqi + slug tuntunshu
    "addon_7690fdd8_tuntunshu",
    "7690fdd8-tuntunshu",
    "7690fdd8_tuntunshu",
    # 本地版 / slug 直接叫 tuntunshu 的情况
    "addon_local_tuntunshu",
    "addon_tuntunshu",
    "tuntunshu",
    # 兼容改名前的旧 slug，方便还没升级的实例
    "expiry_keeper_v2",
    "addon_local_expiry_keeper_v2",
    "127.0.0.1",
    "localhost",
)

#: 全角 → 半角（数字、字母、标点）；中文标点不在这个区间，保持原样
_FULLWIDTH = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)}
#: 括号里的补充说明不参与匹配：「鸡蛋（约 2 个）」→「鸡蛋」
_BRACKETS = re.compile(r"[（(【\[][^)）】\]]*[)）】\]]")
#: 名称结束的位置：空白、数字、斜杠（「500g」「2/3 个」）
_NAME_END = re.compile(r"[\s0-9/／]+")
#: 行尾的模糊用量
_VAGUE_AMOUNT = re.compile(r"(适量|少许|若干|一些|些许|按需)$")
#: 单字调料的常见切配后缀：「葱花」「蒜末」「姜片」「葱段」都还是常备
_STAPLE_SUFFIX = ("花", "末", "丝", "片", "段", "蓉", "泥", "碎", "粒", "汁", "粉", "瓣")
#: 菜谱里出现但不需要「在库」的常备项
DEFAULT_STAPLES: tuple[str, ...] = (
    "盐",
    "食盐",
    "糖",
    "白糖",
    "冰糖",
    "红糖",
    "油",
    "食用油",
    "植物油",
    "橄榄油",
    "香油",
    "生抽",
    "老抽",
    "酱油",
    "醋",
    "香醋",
    "陈醋",
    "料酒",
    "黄酒",
    "淀粉",
    "生粉",
    "胡椒粉",
    "白胡椒",
    "黑胡椒",
    "花椒",
    "八角",
    "桂皮",
    "香叶",
    "干辣椒",
    "辣椒粉",
    "鸡精",
    "味精",
    "蚝油",
    "豆瓣酱",
    # 各种「酱」是复合调料，不是「番茄」「辣椒」这些食材本身。
    # 不列进来的话，「番茄酱 2 勺」会被判成「有番茄」，整道菜的可做判断就虚了
    "番茄酱",
    "甜面酱",
    "芝麻酱",
    "沙拉酱",
    "辣椒酱",
    "花生酱",
    "葱",
    "姜",
    "蒜",
    "水",
    "清水",
    "温水",
    "热水",
    "冰块",
)

# 缓存：key = 用户配置的地址或 "auto"，value = (monotonic 时间, 快照)
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_LOCK = asyncio.Lock()
# 探测成功后记住这个地址，下次先试它，不必再陪跑其余候选
_RESOLVED = ""


# ---------------------------------------------------------------------------
# 名称归一化与匹配（纯函数，方便单测）
# ---------------------------------------------------------------------------


def normalize(text: str) -> str:
    """统一大小写 / 全半角 / 空白，去掉括号补充说明。"""
    body = _BRACKETS.sub("", text or "")
    body = body.translate(_FULLWIDTH)
    return re.sub(r"\s+", "", body).lower()


def ingredient_name(line: str) -> str:
    """从一行配料里抠出食材名：「番茄 2 个」→「番茄」，「盐适量」→「盐」。"""
    text = _BRACKETS.sub("", line or "").strip()
    text = _VAGUE_AMOUNT.sub("", text)
    head = _NAME_END.split(text, maxsplit=1)[0]
    return head.strip(" ·-—:：、,，")


def _staple_index(name: str, staples: tuple[str, ...]) -> bool:
    """是不是常备调味料。

    单字只在「完全相等」或「加了个切配后缀」时算：
    「葱花」「蒜末」「姜片」是常备，「油麦菜」「蒜苗」不是。
    两字以上允许被更长的名字包含：「干辣椒」算「辣椒」，「白胡椒粉」算「胡椒粉」。
    """
    target = normalize(name)
    if not target:
        return False
    for item in staples:
        staple = normalize(item)
        if not staple:
            continue
        if target == staple:
            return True
        if len(staple) == 1:
            if target.startswith(staple) and target[len(staple):] in _STAPLE_SUFFIX:
                return True
            continue
        if staple in target:
            return True
    return False


def _aliases(raw: Any) -> list[str]:
    """食材别名。屯屯鼠存的是逗号分隔字符串，也兼容数组。"""
    if isinstance(raw, list):
        parts = [str(item or "") for item in raw]
    else:
        parts = str(raw or "").replace("，", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


# 命中层级：数字越小越可信。食材正名 > 食材别名 > 没挂食材的商品名兜底
TIER_INGREDIENT = 0
TIER_ALIAS = 1
TIER_NAME = 2


def _stock_terms(item: dict[str, Any]) -> list[tuple[str, int]]:
    """
    一个批次能用来匹配的全部词，带可信层级。

    挂了食材就只用食材正名 + 别名：商品名里常带品牌和规格（「伊利纯牛奶 250ml」），
    拿它去比菜谱只会误伤。没挂食材的旧数据才退回商品名，保证升级后不失效。
    """
    terms: list[tuple[str, int]] = []
    ingredient = normalize(item.get("ingredient") or "")
    if ingredient:
        terms.append((ingredient, TIER_INGREDIENT))
        for alias in item.get("ingredient_aliases") or []:
            probe = normalize(alias)
            if probe and probe != ingredient:
                terms.append((probe, TIER_ALIAS))
        return terms

    name = normalize(item.get("name") or "")
    if name:
        terms.append((name, TIER_NAME))
    return terms


def _fefo_key(item: dict[str, Any]) -> tuple[int, int]:
    """批次优先级：未过期优先，其中剩余天数少的优先；没过期日的最后，过期的最末。"""
    days = item.get("days_left")
    if days is None:
        return (2, 0)
    if days >= 0:
        return (0, days)
    return (1, -days)


def _stock_hit(
    name: str, stock: list[dict[str, Any]], stock_terms: list[list[tuple[str, int]]]
) -> int | None:
    """在库存里找这条配料，命中返回下标（用于统计临期 / 过期命中）。

    同一食材常有多批：新买的一盒 + 冰箱里快过期的一盒。必须按 FEFO 挑
    「先用快过期的」，但**不能**让已过期的批次抢走命中——否则一道菜明明
    可以用新鲜牛奶做，却被判成「含过期牛奶」，推荐结果就偏了。

    排序口径：先看命中层级（食材正名 > 别名 > 商品名兜底），
    同层里再看 FEFO。所以「西红柿」会优先命中食材「番茄」，
    而不是某个恰好叫「西红柿炒蛋调料」的未归类商品。
    """
    target = normalize(name)
    if not target:
        return None

    exact: list[tuple[int, int]] = []
    loose: list[tuple[int, int]] = []
    for index, terms in enumerate(stock_terms):
        best_exact: int | None = None
        best_loose: int | None = None
        for term, tier in terms:
            if not term:
                continue
            if term == target:
                best_exact = tier if best_exact is None else min(best_exact, tier)
                continue
            # 单字不参与包含匹配：「油」不能吃「油麦菜」，「鸡」不能吃「鸡蛋」
            if len(term) < 2:
                continue
            if term in target or target in term:
                best_loose = tier if best_loose is None else min(best_loose, tier)
        if best_exact is not None:
            exact.append((best_exact, index))
        elif best_loose is not None:
            loose.append((best_loose, index))

    for group in (exact, loose):
        if group:
            return min(group, key=lambda pair: (pair[0], _fefo_key(stock[pair[1]])))[1]
    return None


def prepare_items(raw: Iterable[dict[str, Any]], expiring_days: int, today: date | None = None) -> list[dict[str, Any]]:
    """把屯屯鼠的批次统一成前端要的形状，并补 days_left / status。"""
    today = today or date.today()
    items: list[dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        expires_on = str(row.get("expire_on") or row.get("expires_on") or "").strip()
        days_left: int | None = None
        if expires_on:
            try:
                days_left = (date.fromisoformat(expires_on) - today).days
            except ValueError:
                days_left = None
        if days_left is None:
            status = PANTRY_STATUS_UNKNOWN
        elif days_left < 0:
            status = PANTRY_STATUS_EXPIRED
        elif days_left <= expiring_days:
            status = PANTRY_STATUS_EXPIRING
        else:
            status = PANTRY_STATUS_FRESH

        qty = row.get("qty")
        unit = str(row.get("unit") or "").strip()
        amount = ""
        if isinstance(qty, (int, float)) and not isinstance(qty, bool):
            number = f"{qty:g}"
            amount = f"{number}{unit}" if unit else number
        elif isinstance(row.get("amount"), str):
            amount = row["amount"].strip()

        items.append(
            {
                "id": row.get("id"),
                "name": name,
                # 食材字典：屯屯鼠那边挂在批次上的归类。没归类就是空串，
                # 匹配时会退回商品名，见 _stock_terms。
                "ingredient": str(row.get("ingredient") or "").strip(),
                "ingredient_kind": str(row.get("ingredient_kind") or "").strip(),
                "ingredient_aliases": _aliases(row.get("ingredient_aliases")),
                "amount": amount,
                "location": str(row.get("location") or "").strip(),
                "category": str(row.get("category") or "").strip(),
                "image": str(row.get("image") or "").strip(),
                "expires_on": expires_on,
                "days_left": days_left,
                "status": status,
            }
        )
    # 有日期的排前面，按天数升序；没日期的沉底（和屯屯鼠自己的排序一致）
    items.sort(
        key=lambda item: (
            item["days_left"] is None,
            item["days_left"] if item["days_left"] is not None else 0,
            item["name"],
        )
    )
    return items


def label(item: dict[str, Any]) -> str:
    """
    展示用的名字：优先食材（鸡蛋），没有才用商品名（鲜鸡蛋 500g）。

    页面上的「先吃掉这些」和「用掉 xx」说食材名更有用——用户要的是
    「该做鸡蛋了」，不是「该做那盒 500g 的散装鸡蛋了」。同一食材的多批
    也因此能合成一条，不会连着出现三遍。
    """
    return str(item.get("ingredient") or item.get("name") or "")


def analyze(
    recipes: Iterable[dict[str, Any]],
    stock: list[dict[str, Any]],
    staples: tuple[str, ...],
    expiring_days: int,
) -> dict[str, Any]:
    """逐道菜算「用什么、缺什么、能不能做」。

    返回的每一道都带 cookable / missing / have / expiring，
    前端按 cookable 分段，不需要自己再算一遍。
    """
    stock_terms = [_stock_terms(item) for item in stock]
    # 只把「还没过期、但快到期」的算进推荐加分。
    # 已经过期的不计入：推荐拿过期食材做菜是不负责任的，它们单独提示处理。
    expiring_indexes = {
        index
        for index, item in enumerate(stock)
        if item["days_left"] is not None and 0 <= item["days_left"] <= expiring_days
    }
    expired_indexes = {
        index
        for index, item in enumerate(stock)
        if item["days_left"] is not None and item["days_left"] < 0
    }

    results: list[dict[str, Any]] = []
    for recipe in recipes:
        raw_text = str(recipe.get("ingredients") or "")
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        have: list[str] = []
        missing: list[str] = []
        staples_hit: list[str] = []
        expiring_used: list[str] = []
        expired_used: list[str] = []
        used_indexes: set[int] = set()

        for line in lines:
            name = ingredient_name(line)
            if not name:
                continue
            if _staple_index(name, staples):
                staples_hit.append(line)
                continue
            index = _stock_hit(name, stock, stock_terms)
            if index is None:
                missing.append(line)
                continue
            have.append(line)
            if index not in used_indexes:
                used_indexes.add(index)
                if index in expiring_indexes:
                    expiring_used.append(label(stock[index]))
                if index in expired_indexes and label(stock[index]) not in expired_used:
                    expired_used.append(label(stock[index]))

        total = len(have) + len(missing)
        results.append(
            {
                "recipe_id": recipe.get("id"),
                "title": str(recipe.get("title") or ""),
                "category": str(recipe.get("category") or ""),
                "image": str(recipe.get("image") or ""),
                "favorite": bool(recipe.get("favorite")),
                "is_bake": bool(recipe.get("is_bake")),
                "total": total,
                "have": have,
                "missing": missing,
                "staples": staples_hit,
                "expiring": expiring_used,
                # 用到了过期食材：仍然算「材料齐」，但页面要提醒，别让人以为是新鲜的
                "expired_used": expired_used,
                "cookable": bool(total) and not missing,
                "coverage": round(len(have) / total, 2) if total else 0.0,
                "has_ingredients": bool(lines),
            }
        )

    # 能做的排前面；同样能做，用掉的临期食材越多越靠前，其次少碰过期食材，
    # 再看得补几样。这样「番茄炒蛋」会排在「用过期生菜凑出来的一道」前面。
    results.sort(
        key=lambda item: (
            not item["cookable"],
            -len(item["expiring"]),
            len(item["expired_used"]),
            len(item["missing"]),
            -item["coverage"],
            item["title"],
        )
    )
    return {
        "recipes": results,
        "summary": {
            "recipes": len(results),
            "cookable": sum(1 for item in results if item["cookable"]),
            "almost": sum(
                1 for item in results if not item["cookable"] and item["has_ingredients"] and len(item["missing"]) <= 2
            ),
            "expiring_items": len({label(stock[index]) for index in expiring_indexes}),
        },
    }


# ---------------------------------------------------------------------------
# 取数：候选地址探测 + TTL 缓存
# ---------------------------------------------------------------------------


def _candidate_urls(configured: str) -> list[str]:
    """候选地址。

    用户显式配了地址就只认它（配错了应该报错让人看见，而不是偷偷连到别的实例）；
    没配才按容器名 → 本机逐层试。
    """
    if configured:
        return [configured.rstrip("/")]
    return [f"http://{host}:{DEFAULT_PORT}" for host in _CANDIDATE_HOSTS]


async def _discover_from_supervisor(timeout: float) -> list[str]:
    """向 Supervisor 问已安装加载项，找出屯屯鼠的容器地址。

    仓库版加载项的完整 slug 带仓库 ID，取决于添加仓库时 URL 的写法；
    写死候选难免对不上，所以有 SUPERVISOR_TOKEN（config.yaml 开了 hassio_api）时
    直接读 /addons 列表。失败静默返回空，继续用上面的静态候选。
    """
    token = os.getenv("SUPERVISOR_TOKEN", "").strip()
    if not token:
        return []
    client_timeout = aiohttp.ClientTimeout(total=min(max(timeout, 0.5), 2.0))
    try:
        async with aiohttp.ClientSession(timeout=client_timeout) as session:
            async with session.get(
                "http://supervisor/addons",
                headers={"Authorization": f"Bearer {token}"},
            ) as response:
                if response.status != 200:
                    return []
                payload = await response.json(content_type=None)
    except Exception:  # noqa: BLE001
        return []

    addons = payload.get("data", {}).get("addons") if isinstance(payload, dict) else None
    if not isinstance(addons, list):
        return []
    urls: list[str] = []
    for addon in addons:
        if not isinstance(addon, dict):
            continue
        slug = str(addon.get("slug") or "").strip()
        name = str(addon.get("name") or "")
        if not slug:
            continue
        if "tuntunshu" not in slug.lower() and "屯屯鼠" not in name:
            continue
        hosts = [f"addon_{slug}", slug, slug.replace("_", "-")]
        ip = str(addon.get("ip_address") or addon.get("ip") or "").strip()
        if ip and ip not in ("0.0.0.0", "::"):
            hosts.append(ip)
        for host in hosts:
            url = f"http://{host}:{DEFAULT_PORT}"
            if url not in urls:
                urls.append(url)
    return urls


async def _probe(
    urls: list[str], timeout: float
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """并行试所有候选，返回 (命中的地址, 条目, 失败原因列表)。

    并行是为了别让「连不上」把页面拖成 4×超时：
    串行时 4 个地址各等 3 秒，打开一次页面要 12 秒；并行最多等一个超时。
    """
    outcomes = await asyncio.gather(
        *[_fetch_items(url, timeout) for url in urls], return_exceptions=True
    )
    errors: list[str] = []
    for url, outcome in zip(urls, outcomes):
        if isinstance(outcome, Exception):
            errors.append(f"{url} → {type(outcome).__name__}")
            continue
        return url, outcome, errors
    return "", [], errors or ["没有可用的候选地址"]


async def _fetch_items(url: str, timeout: float) -> list[dict[str, Any]]:
    """拉在库清单。非 200 或 JSON 形状不对都当失败，交给上层换下一个地址。"""
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout) as session:
        async with session.get(f"{url}/api/items", params={"filter": "active"}) as response:
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status}")
            data = await response.json(content_type=None)
    if not isinstance(data, list):
        raise RuntimeError("返回的不是数组")
    return [row for row in data if isinstance(row, dict)]


def _snapshot_payload(
    *,
    ok: bool,
    url: str,
    items: list[dict[str, Any]],
    error: str,
    cached: bool,
    fallback: str,
) -> dict[str, Any]:
    return {
        "ok": ok,
        "url": url,
        "items": items,
        "count": len(items),
        "error": error,
        "cached": cached,
        "fallback": fallback,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


async def snapshot(cfg: Any, *, force: bool = False) -> dict[str, Any]:
    """拿到当前库存快照；永远返回 dict，不会抛异常。

    cfg 需要的字段：pantry_source_url / pantry_source_timeout /
    pantry_cache_seconds / pantry_expiring_days。
    缓存是按「配置的地址」分桶的，改了地址不会吃到旧桶的数据。
    """
    configured = (cfg.pantry_source_url or "").strip()
    bucket = configured or "auto"
    ttl = max(0, int(cfg.pantry_cache_seconds))
    now = time.monotonic()

    if not force:
        hit = _CACHE.get(bucket)
        if hit and now - hit[0] < ttl:
            payload = dict(hit[1])
            payload["cached"] = True
            return payload

    # 并发合并：同时来十个请求，只有一个真去连屯屯鼠
    async with _LOCK:
        if not force:
            hit = _CACHE.get(bucket)
            if hit and time.monotonic() - hit[0] < ttl:
                payload = dict(hit[1])
                payload["cached"] = True
                return payload

        global _RESOLVED

        urls = _candidate_urls(configured)
        if not configured:
            for url in await _discover_from_supervisor(cfg.pantry_source_timeout):
                if url not in urls:
                    urls.append(url)
        # 上次成功的地址放最前面：常见情况是「一直用同一个」，省掉无谓猜测
        if _RESOLVED and _RESOLVED in urls:
            urls = [_RESOLVED] + [url for url in urls if url != _RESOLVED]

        if len(urls) == 1:
            try:
                raw = await _fetch_items(urls[0], cfg.pantry_source_timeout)
                hit_url, items_raw, errors = urls[0], raw, []
            except Exception as exc:  # noqa: BLE001
                hit_url, items_raw, errors = "", [], [f"{urls[0]} → {type(exc).__name__}"]
        else:
            hit_url, items_raw, errors = await _probe(urls, cfg.pantry_source_timeout)

        if hit_url:
            _RESOLVED = hit_url
            items = prepare_items(items_raw, cfg.pantry_expiring_days)
            payload = _snapshot_payload(
                ok=True, url=hit_url, items=items, error="", cached=False, fallback=""
            )
            _CACHE[bucket] = (time.monotonic(), payload)
            return payload

        payload = _snapshot_payload(
            ok=False,
            url=configured,
            items=[],
            error="；".join(errors),
            cached=False,
            fallback="",
        )
        _CACHE[bucket] = (time.monotonic(), payload)
        return payload


def invalidate() -> None:
    """清缓存。调试用：改完屯屯鼠数据不想等 TTL 就调它。"""
    _CACHE.clear()
