/** 前后端共享的数据结构（手写，改字段时同步后端 service.py） */

export interface Recipe {
  id: number
  title: string
  category: string
  tags: string[]
  servings: number
  prep_minutes: number
  cook_minutes: number
  ingredients: string
  steps: string
  note: string
  image: string
  favorite: boolean
  /** 烘焙方子：独立入口，但和食谱共用这张表，照样进能做啥 / 日历 / 贴纸墙 */
  is_bake: boolean
  /** 烘焙：模具 / 尺寸，如「6 寸圆模」 */
  bake_tin: string
  /** 烘焙：烘烤温度（℃），0 = 没填 */
  bake_temp_c: number
  /** 烘焙：烘烤时间（分钟），0 = 没填 */
  bake_minutes: number
  cook_count: number
  created_at: string
  updated_at: string
}

/** 新建 / 更新时提交的字段 */
export type RecipeInput = Omit<
  Recipe,
  'id' | 'created_at' | 'updated_at' | 'cook_count'
>

export interface CategoryCount {
  name: string
  count: number
}

export interface CookLog {
  id: number
  recipe_id: number
  cooked_on: string
  note: string
  created_at: string
}

export interface CalendarItem {
  log_id: number
  recipe_id: number
  title: string
  image: string
  note: string
  is_bake: boolean
}

export interface CalendarDay {
  date: string
  count: number
  items: CalendarItem[]
}

export interface CalendarPayload {
  month: string
  days: CalendarDay[]
}

export interface Stats {
  /** 普通食谱数（不含烘焙） */
  recipes: number
  /** 烘焙方子数 */
  baking: number
  /** 收藏的普通食谱数（不含烘焙） */
  favorites: number
  cooks: number
  /** 至少做过一次的普通食谱道数（不含烘焙） */
  cooked: number
  /** 一次都没做过的普通食谱道数，侧栏「没做过」用它（不含烘焙） */
  uncooked: number
  /** 咖啡配方数 */
  coffee: number
  /** 调酒配方数 */
  cocktails: number
}

/** 咖啡 / 调酒模块：同一张 drinks 表，kind 区分 */
export type DrinkKind = 'coffee' | 'cocktail'

export interface Drink {
  id: number
  kind: DrinkKind
  title: string
  /** 咖啡：冲煮方式；调酒：调法（摇匀 / 搅拌…） */
  method: string
  /* ---- 咖啡专用 ---- */
  beans: string
  roast: string
  grind: string
  dose_g: number
  water_g: number
  temp_c: number
  brew_seconds: number
  /* ---- 调酒专用 ---- */
  base: string
  ingredients: string
  glass: string
  ice: string
  garnish: string
  abv: number
  /* ---- 共用 ---- */
  tags: string[]
  rating: number
  steps: string
  note: string
  image: string
  favorite: boolean
  /** 咖啡粉水比（1:ratio），后端按 water_g / dose_g 算好；调酒恒为 0 */
  ratio: number
  created_at: string
  updated_at: string
}

export type DrinkInput = Omit<Drink, 'id' | 'created_at' | 'updated_at' | 'ratio'>

/** 功能开关快照，来自 GET /api/features */
export interface Features {
  pantry: boolean
  pantry_expiring_days: number
}

export type PantryStatus = 'expired' | 'expiring' | 'fresh' | 'unknown'

/** 食材保管（预留模块，FEATURE_PANTRY=1 才会有数据） */
export interface PantryItem {
  id: number
  name: string
  amount: string
  location: string
  expires_on: string
  note: string
  /** 距到期天数：负数是已过期，null 表示没记保质期 */
  days_left: number | null
  status: PantryStatus
  created_at: string
  updated_at: string
}

export type PantryInput = Partial<
  Pick<PantryItem, 'name' | 'amount' | 'location' | 'expires_on' | 'note'>
>

/** 反查结果：用临期食材能做的菜 */
export interface PantrySuggestion {
  recipe_id: number
  title: string
  category: string
  image: string
  favorite: boolean
  matched: string[]
  score: number
  missing: string[]
}

export interface PantrySuggestionPayload {
  today: string
  days: number
  items: PantryItem[]
  suggestions: PantrySuggestion[]
}

/* ------------------------------------------------------------------ *
 * 联动「屯屯鼠」：只读对方库存，算「现在能做哪道菜」
 *
 * 注意 KitchenItem 和 PantryItem 形状几乎一样，但来源不同：
 * 前者来自屯屯鼠的 /api/items，后者来自食记自己的 pantry 表。
 * 后端会把两边归一成同一形状，前端不用关心区别。
 * ------------------------------------------------------------------ */

export interface KitchenItem {
  id: number | null
  name: string
  /**
   * 食材字典里的正名（鸡蛋 / 白菜）。屯屯鼠那边给批次挂的归类，
   * 匹配菜谱时优先用它；空串 = 没归类，后端会退回商品名。
   */
  ingredient: string
  /** 食材大类（蛋奶/蔬菜…），只用来展示 */
  ingredient_kind: string
  /** 别名（西红柿、番茄），后端匹配用，前端一般不用 */
  ingredient_aliases: string[]
  amount: string
  location: string
  category: string
  image: string
  expires_on: string
  days_left: number | null
  status: PantryStatus
}

/** 数据源状态：origin=none 表示屯屯鼠没连上、本地表也没开 */
export interface KitchenSource {
  origin: 'tuntunshu' | 'local' | 'none'
  configured: boolean
  ok: boolean
  url: string
  error: string
  count: number
  cached: boolean
  fetched_at: string
}

export interface KitchenRecipe {
  recipe_id: number
  title: string
  category: string
  image: string
  favorite: boolean
  /** 烘焙方子：卡片上带个小标，点进去走 /baking/:id */
  is_bake: boolean
  /** 计入判断的配料行数（常备调料不算在内） */
  total: number
  have: string[]
  missing: string[]
  /** 命中的常备调料，只作说明，不影响 cookable */
  staples: string[]
  /** 这道菜能用掉的临期食材名 */
  expiring: string[]
  /** 这道菜用到的已过期食材名：仍然算材料齐，但页面要提醒 */
  expired_used: string[]
  cookable: boolean
  coverage: number
  has_ingredients: boolean
}

export interface KitchenSummary {
  recipes: number
  cookable: number
  almost: number
  expiring_items: number
}

export interface KitchenPlan {
  source: KitchenSource
  today: string
  days: number
  stock: KitchenItem[]
  /** 还没过期、但 days 天内到期：参与推荐加分 */
  expiring: KitchenItem[]
  /** 已经过期：只提示处理，不进推荐 */
  expired: KitchenItem[]
  expiring_names: string[]
  /** 在库但没在屯屯鼠里挂食材的条数：>0 时页面提示去归类，匹配会退化按商品名 */
  untagged: number
  summary: KitchenSummary
  recipes: KitchenRecipe[]
}

export interface KitchenRecipePayload {
  recipe: KitchenRecipe
  source: KitchenSource
  days: number
}
