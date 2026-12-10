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
  recipes: number
  favorites: number
  cooks: number
  /** 至少做过一次的食谱道数 */
  cooked: number
  /** 一次都没做过的食谱道数，侧栏「没做过」用它 */
  uncooked: number
}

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
