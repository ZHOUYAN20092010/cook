/**
 * 食材保管（预留模块）的接口封装。
 *
 * 后端由 FEATURE_PANTRY 控制，关着时：
 * - GET /api/features 返回 { pantry: false }
 * - /api/pantry/* 一律 501，client 不重试
 * 页面接入前先调 features()，拿到 true 再显示入口，别硬编码。
 */
import { api } from './client'
import type {
  Features,
  KitchenPlan,
  KitchenRecipePayload,
  PantryInput,
  PantryItem,
  PantrySuggestionPayload,
} from '@/types'

export const pantryApi = {
  features: () => api.get<Features>('/api/features'),
  list: () => api.get<PantryItem[]>('/api/pantry'),
  create: (body: PantryInput) => api.post<PantryItem>('/api/pantry', body),
  update: (id: number, body: PantryInput) =>
    api.patch<PantryItem>(`/api/pantry/${id}`, body),
  remove: (id: number) => api.del<void>(`/api/pantry/${id}`),
  suggestions: (days?: number, limit = 20) => {
    const params = new URLSearchParams()
    if (days != null) params.set('days', String(days))
    if (limit) params.set('limit', String(limit))
    const query = params.toString()
    return api.get<PantrySuggestionPayload>(
      `/api/pantry/suggestions${query ? `?${query}` : ''}`,
    )
  },

  /**
   * 联动「屯屯鼠」：能做 / 差一点 / 临期推荐一次拿全。
   *
   * 数据源连不上时接口仍是 200，只是 source.ok=false、库存为空——
   * 页面据此显示「未连接」引导，不要当错误处理。
   */
  kitchen: (days?: number, limit = 60, refresh = false) => {
    const params = new URLSearchParams()
    if (days != null) params.set('days', String(days))
    if (limit) params.set('limit', String(limit))
    if (refresh) params.set('refresh', '1')
    const query = params.toString()
    return api.get<KitchenPlan>(`/api/kitchen${query ? `?${query}` : ''}`)
  },

  /** 单道菜的备料情况（详情页顶部「材料齐了 / 还差几样」）。 */
  kitchenRecipe: (recipeId: number, days?: number) => {
    const params = new URLSearchParams()
    if (days != null) params.set('days', String(days))
    const query = params.toString()
    return api.get<KitchenRecipePayload>(
      `/api/kitchen/recipe/${recipeId}${query ? `?${query}` : ''}`,
    )
  },
}
