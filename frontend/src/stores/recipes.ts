/**
 * 食谱列表状态（Pinia setup store）。
 * 只存「当前筛选条件下的列表」和加载状态，不做全量缓存。
 * 分类候选单独拉一次，给首页的筛选条和编辑页的下拉共用。
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { api } from '@/api/client'
import type { CategoryCount, Recipe } from '@/types'

export const useRecipesStore = defineStore('recipes', () => {
  const recipes = ref<Recipe[]>([])
  const categories = ref<CategoryCount[]>([])
  const keyword = ref('')
  const category = ref('')
  const tag = ref('')
  /** 做过 / 没做过，对应首页的分段筛选 */
  const cooked = ref<'' | 'yes' | 'no'>('')
  /** 只看收藏 */
  const favorite = ref(false)
  /**
   * 模块口径：'no' = 只要普通食谱（首页默认），'yes' = 只要烘焙方子。
   * 烘焙和食谱共用 recipes 表，靠这个参数把两个入口的列表分开。
   */
  const bake = ref<'yes' | 'no'>('no')
  const loading = ref(false)
  const error = ref('')

  /** 标签候选从当前列表里收集（简单框架先不单独建标签表） */
  const allTags = computed(() =>
    Array.from(new Set(recipes.value.flatMap((recipe) => recipe.tags))).sort((a, b) =>
      a.localeCompare(b, 'zh-CN'),
    ),
  )

  async function fetchRecipes() {
    loading.value = true
    error.value = ''
    try {
      const params = new URLSearchParams()
      if (keyword.value.trim()) params.set('q', keyword.value.trim())
      if (category.value) params.set('category', category.value)
      if (tag.value) params.set('tag', tag.value)
      if (cooked.value) params.set('cooked', cooked.value)
      if (favorite.value) params.set('favorite', '1')
      params.set('bake', bake.value)
      const query = params.toString()
      recipes.value = await api.get<Recipe[]>(`/api/recipes${query ? `?${query}` : ''}`)
    } catch (err) {
      error.value = err instanceof Error ? err.message : '加载失败'
    } finally {
      loading.value = false
    }
  }

  async function fetchCategories() {
    try {
      // 分类跟着模块走：烘焙页的胶囊只显示烘焙里出现过的分类和数量
      categories.value = await api.get<CategoryCount[]>(`/api/categories?bake=${bake.value}`)
    } catch {
      // 分类只是筛选增强，拉不到不影响主列表
    }
  }

  return {
    recipes,
    categories,
    keyword,
    category,
    tag,
    cooked,
    favorite,
    bake,
    loading,
    error,
    allTags,
    fetchRecipes,
    fetchCategories,
  }
})
