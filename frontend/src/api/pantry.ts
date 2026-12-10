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
}
