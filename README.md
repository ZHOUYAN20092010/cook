# 食记 · 我的食谱

记录美食做法的小项目。技术骨架沿用屯屯鼠的四层结构，视觉仿 iOS 的食记 Foodii，交互细节借屯屯鼠（分段筛选、一键快捷 + 撤销条、悬浮新增），并且**可以直接嵌进 Home Assistant 仪表盘**。

0.2.0 起和「屯屯鼠」打通：拿对方的在库食材反查哪道菜现在就能做、还差几样、这顿能顺带用掉哪些临期食材（见「联动『屯屯鼠』：能做啥」）。0.2.1 起改为**按屯屯鼠的食材字典**匹配（食材正名 > 别名 > 商品名兜底），不再只靠商品名猜。0.3.0 起新增**咖啡**与**调酒**两个独立模块（见「咖啡与调酒」），有各自的字段、列表、详情和表单。0.4.0 起新增**烘焙**入口（见「烘焙」）：入口独立、字段专属，但数据仍和食谱共用一张表，所以照样能进「能做啥」、日历和贴纸墙。

- 前端：Vue 3 + TypeScript + Vite + Pinia
- 后端：aiohttp + SQLite，`routes → service → repository → db` 四层
- 端口：**8101**（开发时前端 5173），和屯屯鼠的 8100 错开，可同时开

## 快速开始

前置：Python 3.13、Node 20+。

```bash
# 首次装依赖
cd backend && python -m venv .venv && ./.venv/Scripts/python.exe -m pip install -r requirements.txt
cd ../frontend && npm install
cd ..
```

**开发模式**（前后端分开，热更新）：

```bash
node scripts/dev.mjs       # 后端 8101 + 前端 5173，Ctrl+C 一起停
```

**使用模式 / 嵌 HA**（后端直接托管 `frontend/dist`，只有一个端口）：

```bash
cd frontend && npm run build && cd ..
backend/.venv/Scripts/python.exe backend/app.py
# 打开 http://127.0.0.1:8101
```

服务是临时进程，窗口关掉就没了；打不开先看 `netstat -ano | findstr ":8101 :5173"`。

## 界面与交互

| 位置 | 说明 |
|---|---|
| 首页 | 两列白边「贴纸」照片墙（Foodii 风）、搜索、分类胶囊、网格/列表切换、随机翻一道菜 |
| 烘焙 | 独立入口 `/baking`：同样照片墙与分类 / 搜索 / 快捷打卡，卡片带「温度 · 时间」角标、按钮变「烤了」，详情有烘烤参数；数据在 recipes 里，能做啥 / 日历 / 贴纸墙都包含烘焙 |
| 咖啡 / 调酒 | 独立模块：按做法筛选、看收藏、搜索；卡片显示粉水比 / 酒精度与评分；详情看参数与步骤，表单按模块显示专属字段 |
| 分段筛选 | 全部 / 收藏 / 做过 / 没做过，对应接口 `favorite` 与 `cooked` 参数 |
| 卡片「做了」 | 右上角一键记一次今天做菜，底部弹 5 秒撤销条（借屯屯鼠的快捷出库） |
| 详情页 | 大图 + 份数/时间胶囊、食材可勾选、步骤清单、收藏、今天做了、编辑与删除 |
| 美食日历 | 按月看每天做了什么，点格子跳详情 |
| 能做啥 | 读屯屯鼠的在库食材，分「材料齐的 / 差一两样 / 全部」，标出能用掉的临期食材与缺料；顶部是数据源连接状态 |
| 贴纸墙 | 收藏与成就式贴纸展示 |
| 左侧栏 | 浏览（食谱 / 烘焙 / 咖啡 / 调酒 / 能做啥 / 日历 / 贴纸墙）、状态（全部 / 收藏 / 做过 / 没做过）、分类三段，带计数；在烘焙 / 咖啡 / 调酒模块只显示浏览，状态和分类是食谱专用的 |
| 右下角 + | 悬浮新增，替代顶栏按钮，拇指可达 |

**左侧栏的两种形态**（照屯屯鼠的做法，只由 CSS 决定，组件不判断屏宽）：

- **≥1100px**：常驻在左侧，`sticky` 跟随滚动；顶部品牌栏、底部 tab 栏、悬浮 + 全部让位，品牌挪进侧栏，写菜走侧栏底部的「写一道新菜」。主内容列上限 980px 居中，照片墙改三列。
- **<1100px**：变成抽屉，左上角胶囊按钮唤出，点遮罩、按 Esc、选完任意一项、换页都会自动收起。
- 状态和分类直接读写 `stores/recipes.ts`，所以宽屏在侧栏点「做过」、窄屏在页内点分段，两边永远一致（页内分段在宽屏会自动隐藏，避免重复）。
- 侧栏计数来自 `/api/stats`（`recipes / baking / favorites / cooked / uncooked / coffee / cocktails`；`recipes / favorites / cooked / uncooked` 只数非烘焙，和首页列表同口径），分类计数来自 `/api/categories?bake=yes|no`；列表一变或换页就重算。
- `?embed=1` 的 HA 卡片模式**不显示侧栏**——卡片本来就窄，再塞 246px 会把照片墙压没。


## 部署到 HA（加载项，推荐）

装成加载项后 cook 是 HA 的一部分：左侧栏直接打开、不占额外域名、远程访问跟着 HA 走。
这需要 **HA OS** 或 **HA Supervised**（左侧栏有「设置 → 加载项」就是这两种）。

### 1. 打包

```bash
bash scripts/pack-addon.sh
```

脚本生成 `.build/addon`，只含 `config.yaml`、`Dockerfile`、`.dockerignore`、`backend/`（去掉 `.venv` 和 `data`）、`frontend/`（源码 + lock，不含 `node_modules` / `dist`）。
镜像是 **HA 上从源码构建**的，本机不需要装 Docker，也不需要先 `npm run build`：`Dockerfile` 先起一个 `node:22-alpine` 阶段在容器里 `npm ci && npm run build` 产出静态页，再拷进 `python:3.13-slim` 运行时镜像。

### 2. 放进 HA 的 `/addons`

`/addons` 不在共享目录里，二选一：

- **Samba share**：加载项里把 `addons` 加进允许目录，然后资源管理器打开 `\\<HA地址>\addons`，新建 `cook_recipes` 文件夹，把 `.build/addon` 里的**所有内容**（不是文件夹本身）拷进去。
- **SSH**：`scp -r .build/addon/* user@<HA地址>:/addons/cook_recipes/`

层级正确的话，`/addons/cook_recipes/config.yaml` 与 `Dockerfile` 应该同级。

### 3. 安装

1. 设置 → 加载项 → 加载项商店 → 右上角 ⋮ → **检查更新**（不点看不到新目录）
2. 底部「本地加载项」出现「食记 · 我的食谱」→ 安装（首次要现场构建，树莓派约 2–5 分钟）
3. 启动 → 日志出现 `started` 且 `port: 8101` 就成了
4. 加载项详情页打开「在侧边栏显示」，侧栏就有「食记」

> 实测 Supervisor 2026.12：`config.yaml` 里的 `ingress_panel: true` 安装时会被忽略（`info` 返回 `ingress_panel: false`，侧栏不出现入口），必须在详情页手动打开这个开关。等价的 API：`POST /addons/local_<slug>/options` 带 `{"ingress_panel": true}`。开关值会持久化，重启/更新加载项不丢。

### 4. 入口

| 入口 | 地址 | 说明 |
|---|---|---|
| **HA 左侧栏**（推荐） | 侧栏「食记」 | 走 ingress，同源加载，远程访问也正常 |
| 直连 | `http://<HA地址>:8101` | iframe 卡片、调试、PWA 用这个 |

`config.yaml` 里 `ports: 8101/tcp: 8101` 会把端口发布到 HA 主机上，所以直连地址能直接开。
加载项里 `feature_pantry` / `pantry_expiring_days` 可以在加载项配置页改，不用进命令行。

### 5. ingress 打通的五处（缺一个就白屏 / 502）

| 位置 | 做了什么 | 不做会怎样 |
|---|---|---|
| `frontend/vite.config.ts` | `base: './'`，资源变相对路径 | 去 HA 根找 `/assets/x.js` → 404 → 白屏 |
| `index.html` + `backend/app.py` | `<base href="/">`，后端按 `X-Ingress-Path` 换成带前缀的 | `/recipe/1` 刷新时资源解析到 `/recipe/assets/` → 404 |
| `backend/app.py` `IngressRouter` | 路由匹配前剥掉 `/api/hassio_ingress/<token>` | `/api/recipes` 匹配不到，掉进 SPA fallback 返回 HTML，前端当 JSON 解析报错 |
| `frontend/src/utils/base.ts` | API 请求、封面图统一补前缀 | 请求打到 HA Core 上 404，页面「能打开但全是空的」 |
| `config.yaml` `ingress_port: 8101` | Supervisor 默认转发 8099 | **502 Bad Gateway** |

token 每次重启加载项都会变，所以全部是运行时从请求里取，没有一处写死。

### 6. 数据在哪、怎么搬

| 内容 | 加载项内路径 |
|---|---|
| 数据库 | `/data/recipes.db` |
| 封面图 | `/data/media/` |

`/data` 是加载项的持久卷，升级镜像不丢。从电脑搬过去有两种办法：

- **API 灌**（推荐，不碰文件系统）：电脑上起服务后，用脚本把食谱逐条 `POST` 到 `http://<HA地址>:8101/api/recipes`，封面走 `POST /api/recipes/{id}/cover`。
- **拷文件**：先让加载项启动一次生成 `/data`，停掉加载项，把 `recipes.db`（连 `-wal`/`-shm` 一起）和 `media/` 覆盖进去。加载项的 `/data` 在宿主机上是 `/mnt/data/supervisor/addons/data/cook_recipes`（SSH 或 Portainer 里能看到）。

### 7. 升级

改 `config.yaml` 的 `version`（不改版本号 HA 不认新构建）→ 重新打包 → 覆盖 `/addons/cook_recipes` → **重启 Supervisor**（`ha supervisor restart`）→ 加载项页「检查更新」→ 更新。
只改前端也要走这一遍，因为前端在镜像构建阶段打包进 `/app/static`（改完源码直接重新打包即可，不用在本机 `npm run build`）。

### 8. 端口与 DDNSTO

- **走侧栏 / ingress：不用给 8101 做任何映射。** 页面从 HA 自己的域名加载，DDNSTO 只要映射 HA 的 `8123`，远程打开侧栏「食记」就能用，也不会有混合内容问题。
- **只有用 iframe 卡片指向 `http://<HA地址>:8101` 时**才需要 8101 可达：局域网内直接通；远程经 DDNSTO 的 https 域名访问 HA 时，浏览器会拦掉 http 的 iframe，得给 8101 也配一个 https 入口（DDNSTO 再映射一条 `8101`，或反代到子域名）。
- cook **没有登录鉴权**。如果把 8101 映射到公网，请务必在 DDNSTO 侧加访问密码，或只在自己可信网络里开。

### 9. 装不上时先看

| 现象 | 原因 |
|---|---|
| 商店里没有「食记」 | 没点「检查更新」；或目录多套了一层（`/addons/x/x/config.yaml`） |
| 构建卡在拉镜像 | HA 连不上 Docker Hub，`Dockerfile` 已用 DaoCloud；换源改 `config.yaml` 的 `build.args.BUILD_FROM` / `BUILD_NODE`（前端构建走 npmmirror，卡在 `npm ci` 多半是网络） |
| 502 Bad Gateway | `ingress_port` 与实际监听端口不一致 |
| 侧栏打开白屏 | 检查上面第 5 节的五处；用 `:8101` 直连对照一下 |
| 状态反复重启 | 看日志最后几行，多半是 `/data` 权限或 SQLite 打不开 |

## 方式二：iframe 卡片 / panel_iframe（不装加载项）

适合还没有加载项、只想先把页面放进仪表盘的情况。

### 1. 先让服务在局域网可达

后端默认监听 `0.0.0.0:8101`，用电脑的局域网 IP 访问：

```
http://192.168.1.10:8101/?embed=1&theme=dark
```

> 不要写 `127.0.0.1`：iframe 是在浏览器（手机/平板/HA App）里加载的，`127.0.0.1` 指的是那台设备自己。

### 2. 仪表盘加卡片

编辑仪表盘 → 添加卡片 → 手动（YAML）：

```yaml
type: iframe
url: http://192.168.1.10:8101/?embed=1&theme=dark
title: 食记
aspect_ratio: "3:4"
```

`aspect_ratio` 建议 `3:4` 或 `1:1`；也能用 `type: webpage`，效果一样。
想更紧凑就把 `embed=1` 留着——它会收紧留白、隐藏副标题和「选择困难」卡片，并让底部导航更贴边。

### 3. 挂到侧边栏（可选）

`configuration.yaml`：

```yaml
panel_iframe:
  cook:
    title: 食记
    icon: mdi:silverware-fork-knife
    url: http://192.168.1.10:8101/?theme=dark
```

改完重启 HA。侧边栏是整页显示，可以不带 `embed=1`——面板够宽（≥1100px）时 cook 会自己长出左侧栏，和屯屯鼠在 HA 里的观感一致。

### 4. URL 参数

| 参数 | 取值 | 作用 |
|---|---|---|
| `embed` | `1` | 紧凑布局，适合 iframe 卡片；会记在 sessionStorage，页内跳转不丢 |
| `theme` | `dark` / `light` | 强制主题，用来对齐 HA 当前主题；不传则跟随系统 |
| `tab` | `home` / `calendar` / `stickers` | 打开就落在指定页 |

### 5. 注意事项

- **混合内容**：HA 如果是 `https://`，浏览器会拦掉 `http://` 的 iframe。要么 HA 走 http，要么给 cook 也套一层 https 反代。远程访问时最容易踩，这也是方式一（加载项 + ingress）更省事的原因。
- **CSP 放行**：后端已返回 `Content-Security-Policy: frame-ancestors *`，并主动清掉 `X-Frame-Options`，所以 iframe 能加载。想收紧就设环境变量：
  ```bash
  FRAME_ANCESTORS=http://homeassistant.local:8123
  ```
- **常驻**：这种方式里 HA 开机自启不代表 cook 也自启，建议用「任务计划程序」或 nssm 把 `app.py` 注册成服务；装成加载项就没这个问题。
- **尺寸**：卡片宽度别低于 360px，高度建议 ≥ 520px，否则两列照片墙会太挤（低于 430px 已单独收窄一档）。

## 目录与职责

| 路径 | 作用 |
|---|---|
| `config.yaml` | HA 加载项清单：端口 8101、ingress、可选参数（食材保管开关等） |
| `Dockerfile` | 加载项镜像：`node:22-alpine` 阶段现打前端 → `python:3.13-slim` 运行时，基础镜像走 DaoCloud 加速、npm 走 npmmirror |
| `scripts/pack-addon.sh` | 打一个干净的加载项目录，直接丢进 HA 的 `/addons` |
| `backend/app.py` | 进程入口：JSON 日志、ingress 前缀剥离与 `<base>` 注入、iframe/错误/日志/CORS 中间件、静态托管 |
| `backend/config.py` | 配置收口：环境变量 > `/data/options.json` > 默认值；端口、库路径、CORS、功能开关 |
| `backend/errors.py` | `ApiError(status, message)`，业务层唯一该抛的异常 |
| `backend/db.py` | 连接管理（WAL + 串行锁）、建表、轻量迁移（只加列） |
| `backend/repository.py` | 只写 SQL、只回数据；`COLUMNS` 是可写字段白名单 |
| `backend/service.py` | 业务规则：输入校验、标签归一化、封面落盘、404 判断、临期反查 |
| `backend/routes.py` | HTTP 控制器，底部是路由总表 |
| `frontend/src/api/client.ts` | 类型化 fetch，4xx 不重试，5xx 重试 3 次；ingress 下自动补前缀 |
| `frontend/src/utils/base.ts` | `INGRESS_PREFIX` / `assetUrl()`：ingress 面板的请求与图片前缀 |
| `frontend/src/api/pantry.ts` | 食材保管接口封装（预留，先探 `/api/features` 再显示入口） |
| `frontend/src/stores/recipes.ts` | 列表、筛选条件（含 cooked/favorite/bake）、分类候选（分类也跟着 bake 口径走） |
| `frontend/src/components/RecipeCard.vue` | 贴纸卡片 + 「做了」按钮（按钮在链接外，避免 a 套 button） |
| `frontend/src/components/DrinkCard.vue` | 咖啡 / 调酒卡片：照片 + 关键参数角标 + 评分星星 |
| `frontend/src/data/drinkOptions.ts` | 咖啡 / 调酒表单的输入建议（做法、烘焙度、基酒、杯型…），只提示不限制 |
| `frontend/src/views/HomeView.vue` | 首页：照片墙、分段筛选、快捷打卡与撤销条；`/baking` 也复用这一页（路由 `meta.bake` 切文案与 `bake=yes`） |
| `frontend/src/views/DrinkListView.vue` | 咖啡 / 调酒列表共用，路由 `meta.kind` 区分；搜索 / 做法 / 收藏筛选在前端做 |
| `frontend/src/views/DrinkDetailView.vue` | 咖啡 / 调酒详情：参数网格、配方清单、步骤勾选、收藏与编辑 |
| `frontend/src/views/DrinkEditView.vue` | 咖啡 / 调酒新建与编辑共用，按 `meta.kind` 显示不同字段组 |
| `frontend/src/views/CalendarView.vue` | 美食日历 |
| `frontend/src/views/StickersView.vue` | 贴纸墙 |
| `frontend/src/views/RecipeDetailView.vue` | 详情：食材勾选、步骤清单、收藏、打卡；烘焙方子多一块「烘烤参数」，编辑 / 删除链接走 `/baking` |
| `frontend/src/views/RecipeEditView.vue` | 新建/编辑同一组件，靠路径有无 id 区分；按 `form.is_bake` 切烘焙字段组（模具 / 温度 / 时间） |
| `frontend/index.html` | 首屏前读取 `embed` / `theme` 参数，避免 iframe 里闪白 |
| `scripts/dev.mjs` | 一条命令起前后端，打印局域网访问地址 |

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 存活检查 |
| GET | `/api/recipes?q=&category=&tag=&favorite=1&cooked=yes\|no&bake=yes\|no` | 列表，按最近更新排序；`bake=yes` 只要烘焙，`bake=no` 只要普通食谱，不传返回全部（日历 / 贴纸墙 / 能做啥用全部） |
| POST | `/api/recipes` | 新建，201 |
| GET | `/api/recipes/{id}` | 详情，不存在 404 |
| PUT / PATCH | `/api/recipes/{id}` | 部分更新 |
| DELETE | `/api/recipes/{id}` | 删除，204 |
| POST | `/api/recipes/{id}/cover` | 上传封面（multipart，字段名 `file`，≤5MB） |
| GET | `/api/recipes/{id}/cook-logs` | 这道菜的全部做菜记录 |
| POST | `/api/recipes/{id}/cook-logs` | 打卡 `{cooked_on, note}`，同天同菜只留一条（空心得不覆盖旧心得） |
| DELETE | `/api/cook-logs/{id}` | 撤销一条打卡，204 |
| GET | `/api/calendar?month=YYYY-MM` | 月度日历 |
| GET | `/api/stats` | 食谱 / 烘焙 / 收藏 / 做菜总数，以及 `cooked`（做过几道）、`uncooked`（没做过几道）、`baking`（烘焙方子数）、`coffee`（咖啡配方数）、`cocktails`（调酒配方数）；`recipes / favorites / cooked / uncooked` 只数非烘焙 |
| GET | `/api/categories?bake=yes\|no` | 分类候选及数量；`bake` 口径与列表一致 |
| GET | `/api/features` | 功能开关快照 `{pantry, pantry_expiring_days}` |
| GET | `/api/pantry` | 在库食材，含 `days_left` / `status`（预留，默认 501） |
| POST | `/api/pantry` | 新增食材 `{name, amount, location, expires_on, note}`，201 |
| GET | `/api/pantry/{id}` | 单条，不存在 404 |
| PUT / PATCH | `/api/pantry/{id}` | 部分更新 |
| DELETE | `/api/pantry/{id}` | 删除（吃完 / 丢弃），204 |
| GET | `/api/pantry/suggestions?days=&limit=` | 临期食材反查能做的菜（吃食记自己的 pantry 表） |
| GET | `/api/kitchen?days=&limit=&refresh=1` | **联动屯屯鼠**：能做 / 差一点 / 临期推荐，一次拿全 |
| GET | `/api/kitchen/status` | 数据源连通性（页面顶部那条连接状态） |
| GET | `/api/kitchen/recipe/{id}` | 单道菜的备料情况（详情页「材料齐了 / 还差几样」） |
| GET | `/api/drinks?kind=coffee\|cocktail&q=&method=&tag=&favorite=1` | 咖啡 / 调酒列表，按最近更新排序；`kind` 不传返回全部 |
| POST | `/api/drinks` | 新建配方，`kind` 必填（`coffee` / `cocktail`），201 |
| GET | `/api/drinks/{id}` | 配方详情；咖啡附带 `ratio`（粉水比 1:ratio），不存在 404 |
| PUT / PATCH | `/api/drinks/{id}` | 部分更新；不允许改 `kind` |
| DELETE | `/api/drinks/{id}` | 删除配方并清理封面，204 |
| POST | `/api/drinks/{id}/cover` | 上传成品图（multipart，字段名 `file`，≤5MB） |

错误统一 `{"error": "可读文案"}`，状态码 400 / 404 / 500；食材保管未启用时 501。封面文件走 `/media/xxx` 静态托管。

## 数据模型

```sql
recipes(                 -- 家常菜与烘焙共用；is_bake 区分模块
  id, title,             -- 名称，必填
  category, tags,        -- 分类文本；标签为逗号分隔文本
  servings, prep_minutes, cook_minutes,
  ingredients, steps, note,
  image,                 -- 封面 /media/xxx
  favorite,              -- 0/1 收藏
  is_bake,               -- 1 = 烘焙方子（老库启动时自动补列，默认 0）
  bake_tin,              -- 烘焙：模具 / 尺寸，如「6 寸圆模」
  bake_temp_c,           -- 烘焙：上下火温度（℃），0 = 没填
  bake_minutes,          -- 烘焙：烘烤时间（分钟），0 = 没填
  created_at, updated_at
)

cook_logs(
  id, recipe_id, cooked_on,   -- 同天同菜唯一
  note, created_at
)

pantry_items(              -- 食材保管，预留表；API 由 FEATURE_PANTRY 控制
  id, name,                -- 食材名，反查靠它匹配 recipes.ingredients
  amount, location,        -- 数量文本、存放位置（冷藏 / 冷冻 / 常温）
  expires_on,              -- YYYY-MM-DD，'' = 不记保质期
  note, created_at, updated_at
)

drinks(                    -- 咖啡 / 调酒共用，kind 区分模块
  id, kind,                -- coffee | cocktail
  title, method,           -- 咖啡名 / 酒名；冲煮方式 / 调法
  beans, roast, grind,     -- 咖啡：豆子、烘焙度、研磨度
  dose_g, water_g, temp_c, brew_seconds,   -- 咖啡：粉量 g、水量 g、水温 ℃、萃取秒数
  base, ingredients,       -- 调酒：基酒；配方一行一样（咖啡也可填配料）
  glass, ice, garnish, abv,-- 调酒：杯型、冰、装饰、酒精度 % vol
  tags, rating,            -- 风味标签（逗号分隔）；0=未评分，1-5 星
  steps, note, image, favorite,
  created_at, updated_at
)
```

数据库在 `backend/data/recipes.db`，首次启动自动建库；重来就删这个文件（含 `-wal` / `-shm`）。老库升级靠 `db.py` 的 `_MIGRATIONS` 自动加列，不用重建。

## 食材保管（预留开关）

「记录冰箱里有什么 → 临期提醒 → 反查能做的菜」这块这次只落接口，界面没做。默认关闭，开关是一个环境变量：

```bash
FEATURE_PANTRY=1          # 打开 /api/pantry/*；不设或 0 = 关闭
PANTRY_EXPIRING_DAYS=3    # 临期阈值（天），也是反查接口的默认 days
```

关闭时的行为是**明确拒绝**而不是假装不存在，方便调试：

```bash
# 开关状态永远可查，前端据此决定要不要显示入口
curl http://127.0.0.1:8101/api/features
# {"pantry": false, "pantry_expiring_days": 3}

curl http://127.0.0.1:8101/api/pantry
# 501 {"error": "食材保管模块未启用，设置 FEATURE_PANTRY=1 后重启后端"}
```

打开后：

```bash
# 记一条临期食材
curl -X POST http://127.0.0.1:8101/api/pantry \
  -H "Content-Type: application/json" \
  -d '{"name":"番茄","amount":"3 个","location":"冷藏","expires_on":"2026-12-11"}'

# 反查：用 3 天内到期的食材能做什么
curl "http://127.0.0.1:8101/api/pantry/suggestions?days=3&limit=10"
```

反查返回体：

```json
{
  "today": "2026-12-09",
  "days": 3,
  "items": [{"id": 1, "name": "番茄", "days_left": 2, "status": "expiring", "...": "..."}],
  "suggestions": [
    {"recipe_id": 1, "title": "番茄牛腩", "matched": ["番茄"], "score": 1, "missing": ["牛腩 500g"]}
  ]
}
```

匹配口径（`service.pantry_suggestions`）：

- 只拿**已过期 / 临期**的食材去 `recipes.ingredients` 里做大小写不敏感的包含匹配；
- `score` = 命中的食材种类数，越多越前；同分看待补食材少的，最后按菜名；
- 食谱里某行食材在库存中完全找不到，就进 `missing`，能直接回答「还差几样」；
- 短名会误命中（「盐」能命中「盐焗鸡」）。要更准就得把 `ingredients` 拆成关联表、建食材字典，那是下一步的事。

前端接入口的位置：`src/api/pantry.ts` 已封装好全部调用，`pantryApi.features()` 为 true 时在首页/底部导航加「冰箱」入口即可，后端不用再改。

## 联动「屯屯鼠」：能做啥（0.2.0 起）

上面那节是食记**自己**维护食材表；这一节读的是另一个加载项「屯屯鼠」的在库清单。
两者互不写库：食记只 GET 对方的 `/api/items`，对方的数据一个字都不改。

- 页面：侧栏 / 底部导航「能做啥」→ `/kitchen`
- 详情页：多一块「备料」，直接告诉你材料齐没齐、还缺哪几样、这顿能顺带用掉什么临期食材

### 配置

| 环境变量 | 加载项 options | 默认 | 说明 |
|---|---|---|---|
| `PANTRY_SOURCE_URL` | `pantry_source_url` | `""` | 留空自动探测；填了就只连这一个 |
| `PANTRY_SOURCE_TIMEOUT` | — | `3` | 单次 HTTP 超时（秒），0.5–30 |
| `PANTRY_CACHE_SECONDS` | `pantry_cache_seconds` | `60` | 快照缓存，0–3600；失败结果也缓存，避免每次都等超时 |
| `PANTRY_STAPLES` | `pantry_staples` | 内置 42 项 | 常备调味料，逗号分隔，出现在菜谱里也算「有」 |

自动探测（并行试，谁先通用谁）：

1. 静态候选：`addon_7690fdd8_tuntunshu`（GitHub 仓库版，仓库 ID `7690fdd8` + slug `tuntunshu` 的容器名）、`7690fdd8-tuntunshu`、本地版 `addon_local_tuntunshu`、旧版 `tuntunshu_v2` / `addon_local_tuntunshu_v2` 兼容，以及本机开发用的 `127.0.0.1` / `localhost`，端口都是 8100；
2. 运行时再查一次 Supervisor：`config.yaml` 开了 `hassio_api`，后端用 `SUPERVISOR_TOKEN` 调 `GET http://supervisor/addons`，从已安装列表里找 slug 含 `tuntunshu` 或名称是「屯屯鼠」的加载项，按它的实际完整 slug / IP 拼地址。仓库地址末尾多写 `/` 或 `.git` 会改变仓库 ID，交给这一步兜底。

还是连不上时，可在加载项配置里把 `pantry_source_url` 填成屯屯鼠容器地址，例如 `http://addon_<仓库ID>_tuntunshu:8100`（本机开发用 `http://127.0.0.1:8100`）。

连接成功后会记住这个地址，下次先试它；`refresh=1` 才会无视缓存重新探测。
**连不上不会报错**：接口照样 200，只是 `source.ok=false`，页面顶部状态条变灰并给出原因。

### 判定口径

**0.2.1 起改按「屯屯鼠」的食材字典匹配**，不再直接拿商品名去猜。屯屯鼠里每个商品和每个批次都能挂一个食材（鸡蛋、白菜这种受限词表），食记优先用这个口径：

- 同一份库存行可能挂着三层名字，优先级从高到低：

  | 层 | 用什么对 | 什么时候生效 |
  |---|---|---|
  | 0 食材正名 | `ingredient`（如 `番茄`） | 该行挂过食材 |
  | 1 别名 | `ingredient_aliases`（如 `西红柿,洋柿子`） | 同上，正名没对上时接着试 |
  | 2 商品名兜底 | `name`（如 `西红柿（散装）`） | **只有没挂食材的行**才走到这层 |

  同层内仍按 FEFO：未过期优先、先到期优先、无日期次之、已过期最后。所以「新买的番茄」和「快过期的番茄」同时存在时，会报那批快过期的。

- **挂过食材的行只认食材名 + 别名，不再用商品名**。否则「番茄酱」会被当成有番茄——常备料表里补了番茄酱/甜面酱/芝麻酱/沙拉酱/辣椒酱/花生酱，这类复合调料直接算「有」而不占食材。
- 配料按行写，取每行第一个词当食材名（「番茄 2 个」→「番茄」，`500g` / `2/3` 这种数字会切开）；
- 归一化后完全相等算命中；短名（≥2 字）被长名包含也算命中，所以菜谱写「番茄」时，库存里的「小番茄」也能对上（未归类时）；
- 单字（盐、糖、油）只做完全相等，不然「鸡」会命中「鸡蛋」；但「葱花」「蒜末」「姜片」这类切配后缀算常备；
- 常备调味料不计入缺料，否则每道菜都「缺三样」，判断就没意义了；
- **已过期的不进推荐**：`expiring` 只含 `0 ≤ days_left ≤ days`；过期的单列在 `expired` 里，页面上只提示处理，卡片上标「含过期 XX」；
- 排序：能做的在前 → 用掉临期食材多的在前 → 少碰过期食材 → 缺得少 → 菜名。

展示上也有变化：临期 chip、备料清单里显示的是**食材名**（`鸡蛋`），不是商品名（`鲜鸡蛋 500g`），商品名挂在 `title` 里做提示。同一个食材有多批时只报一次，按 `label()` 去重。

**还没归类怎么办**：屯屯鼠里 `ingredient_id = 0` 的批次会退回按商品名匹配（就是升级前的老行为，也能用，只是容易漏同义词）。`/api/kitchen` 会多返回一个 `untagged`（未归类条数），页面顶部会提示「还有 N 样在库商品没归到食材，去『屯屯鼠 → 食材』补一下会更准」。

已知限制：菜谱配料里写的是自由文本，如果它既不是某个食材的正名、也不在别名里，仍然匹配不上（比如菜谱写「西红柿」而没人给它挂别名）。这个只能靠给食材补别名解决。

### 返回体

```bash
curl "http://127.0.0.1:8101/api/kitchen?days=3&limit=20"
```

```json
{
  "source": {"origin": "tuntunshu", "ok": true, "url": "http://127.0.0.1:8100",
             "count": 24, "cached": false, "fetched_at": "2026-12-10T09:45:57", "error": ""},
  "today": "2026-12-10",
  "days": 3,
  "stock": [{"id": 21, "name": "西红柿（散装）", "ingredient": "番茄", "ingredient_kind": "蔬菜",
             "ingredient_aliases": ["西红柿", "洋柿子"], "amount": "8个",
             "days_left": 1, "status": "expiring"}],
  "expiring": [{"id": 21, "name": "西红柿（散装）", "ingredient": "番茄", "...": "同上，按食材去重后每家只留一条"}],
  "expiring_names": ["番茄"],
  "expired": [{"name": "生菜", "ingredient": "", "days_left": -16, "status": "expired"}],
  "untagged": 1,
  "summary": {"recipes": 5, "cookable": 4, "almost": 1, "expiring_items": 2},
  "recipes": [
    {"recipe_id": 3, "title": "番茄炒蛋", "cookable": true,
     "have": ["番茄 2 个", "鸡蛋 3 个"], "missing": [], "staples": ["盐 适量", "葱花 少许"],
     "expiring": ["鸡蛋"], "expired_used": [], "total": 2, "coverage": 1.0}
  ]
}
```

`origin` 三种取值：`tuntunshu`（连上了）/ `local`（退回食记自己的 pantry 表）/ `none`（都没有）。
`stock` / `expiring` / `expired` 里保留原始商品名 `name`，另带 `ingredient` / `ingredient_kind` / `ingredient_aliases`；**展示类字段**（`expiring_names`、`recipes[].expiring`、`expired_used`）已经换成食材名，前端另有 `itemLabel()` 做同一件事。
`untagged` 只在 `origin == "tuntunshu"` 时统计（本地表没有这个维度）。

### 不做的事

- 做菜后**不会**自动扣屯屯鼠的库存——那要对方提供出库接口，属于下一步；
- 不缓存图片、不代理对方的 `/media`，卡片只显示食记自己的封面；
- 不改 `/api/pantry/*` 的行为，两个模块各管各的。

## 烘焙（0.4.0 起）

烘焙做成「入口独立、数据共用」：导航里有单独的「烘焙」入口（`/baking`），列表、卡片、表单和详情按烘焙字段展示；但数据仍存在 `recipes` 表（`is_bake = 1`），所以**烘焙天然参与「能做啥」的备料反查、做菜日历和贴纸墙**，不用另写一套匹配。

| 位置 | 烘焙专属 |
|---|---|
| 字段 | `is_bake`（模块标记）、`bake_tin`（模具 / 尺寸）、`bake_temp_c`（上下火温度 ℃）、`bake_minutes`（烘烤时间，分钟） |
| 列表 | 走 `/api/recipes?bake=yes`；照片左下角角标显示 `170℃ · 40 分钟`，副标题是「分类 · 模具 · 份数」，快捷按钮变成「烤了」 |
| 详情 | 「烘烤参数」网格（模具 / 温度 / 时间 / 准备时间），文案换成 材料 / 步骤 / 烘烤记录 / 今天烤了，编辑与删除后回到 `/baking` |
| 表单 | 只显示准备时间，隐藏烹饪时间；烘烤参数带常用模具与 150–180℃ 快捷选项，新建默认分类「烘焙」 |
| 首页 | 走 `bake=no`，普通食谱列表不会混进烘焙；侧栏「食谱 / 收藏 / 做过 / 没做过」计数也只数普通食谱，烘焙单独由 `baking` 计数 |

- **迁移**：老库启动时 `_MIGRATIONS` 自动补这四列，已有食谱默认 `is_bake = 0`，不用删库重建。
- **分类口径**：`GET /api/categories?bake=yes|no` 跟列表一致，烘焙页的分类胶囊只统计烘焙里出现过的分类。
- **状态筛选**：首页的分段（全部 / 收藏 / 做过 / 没做过）在烘焙页同样可用，`cooked` 看有没有打卡记录，和 `bake` 互不影响。
- **互转**：`PATCH /api/recipes/{id}` 传 `{"is_bake": true}` 就能把一道菜转成烘焙方子（或反过来）；前端按返回的 `is_bake` 自动切换字段组和跳转路径。
- **和咖啡 / 调酒的区别**：咖啡调酒既不进能做啥也不进日历，所以单独一张 `drinks` 表；烘焙要消耗屯屯鼠里的鸡蛋黄油、也要上日历和贴纸墙，所以共用 `recipes` 表、只加列。

## 咖啡与调酒（0.3.0 起）

两个模块共用 `drinks` 表和一组 CRUD，导航里各占一项（`/coffee`、`/cocktails`），侧栏与底部 tab 都有入口。字段按模块展示：

| 模块 | 专属字段 | 卡片角标 |
|---|---|---|
| 咖啡 | 豆子、烘焙度、研磨度、粉量（g）、水量（g）、水温（℃）、萃取时间（秒）、配料（可留空） | 粉水比 `1:x`（没填则水温 / 做法） |
| 调酒 | 基酒、配方（一行一样，如「金酒 45ml」）、杯型、冰、装饰、酒精度（% vol） | 酒精度 `xx% vol`（没填则基酒 / 做法） |

共用：名称、冲煮方式 / 调法、风味标签、评分（1-5 星，可清空）、收藏、成品图、步骤（可逐项勾选）、心得笔记。

- **粉水比**：`water_g / dose_g` 由后端算好放在 `ratio` 字段里（保留 1 位小数），前端直接显示 `1:15`，不用两边各算一遍；水量与粉量填 0 时不显示。
- **搜索与筛选**：列表一次拉全，前端做关键词、做法、只看收藏过滤，个人配方量小、切换没有等待。
- **校验**：`kind` 只能是 `coffee` / `cocktail`；数值有范围（水温 0–100、评分 0–5、酒精度 0–100 等）；`PATCH` 不允许改 `kind`。
- **不做的事**：咖啡 / 调酒不参与做菜日历、贴纸墙和屯屯鼠备料反查；它们的封面同样存 `/data/media/`，删除配方时一并清理。

## 怎么加功能

- **加字段**：`db.py` 的 `SCHEMA` → `repository.py` 的 `COLUMNS` → `service.py` 的 `_clean()` → `frontend/src/types/index.ts` → 表单/详情页；老库加列写进 `_MIGRATIONS`（索引要放在补列之后建）。
- **加接口**：`service.py` 写业务 → `routes.py` 加 handler 和 `register()` 一行 → `api/client.ts` 挂方法。
- **加页面**：建 `views/XxxView.vue` → `router/index.ts` 加懒加载路由 → 全屏页加 `meta.hideChrome` / `meta.hideTab`。
- **加筛选维度**：`repository.list_recipes` 加条件 → `service.list_recipes` 透传 → store 加 ref → 首页分段/胶囊接上。

## 编码约定

- 控制器不写业务，业务层不碰 HTTP，仓储层不抛业务错。
- 所有写入过 `service._clean()`；时间只从 `service.now_str()` 取。
- 密钥只进环境变量；`.env` 不进版本库。
