<!--
  首页：Foodii 式两列照片墙 + 屯屯鼠式分段筛选与快捷打卡。
  - 分段：全部 / 收藏 / 做过 / 没做过（后端 cooked 参数支撑）
  - 分类胶囊：Foodii 的 emoji 图标横滑条
  - 卡片右上角「做了」：一键记一次做菜，底部弹 5 秒撤销条
  - /baking 复用这一页（路由 meta.bake），列表换成 bake=yes、文案换成烘焙口径
-->
<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import CategoryIcon from '@/components/CategoryIcon.vue'
import RecipeCard from '@/components/RecipeCard.vue'
import { api } from '@/api/client'
import { useRecipesStore } from '@/stores/recipes'
import type { CookLog, Recipe } from '@/types'

const store = useRecipesStore()
const route = useRoute()
const router = useRouter()
const { recipes, categories, allTags, keyword, category, tag, cooked, favorite, bake, loading, error } =
  storeToRefs(store)

/** 烘焙模式：/baking 与首页共用这一页 */
const bakeMode = computed(() => route.meta.bake === true)
const copy = computed(() =>
  bakeMode.value
    ? {
        title: '今天烤点什么？',
        subtitle: (total: number) => `共 ${total} 个烘焙方子，把好味道留下来`,
        search: '搜点心名、材料或标签',
        luckySmall: '让食记随机翻一个方子',
        empty: '还没有烘焙方子，先记下第一个吧',
        noMatch: '没有找到匹配的方子',
        emptyCta: '写第一个烘焙方子',
        newPath: '/baking/new',
      }
    : {
        title: '今天吃什么？',
        subtitle: (total: number) => `共 ${total} 道食谱，把好味道留下来`,
        search: '搜菜名、食材或标签',
        luckySmall: '让食记随机翻一道菜',
        empty: '还没有食谱，先记下第一道菜吧',
        noMatch: '没有找到匹配的食谱',
        emptyCta: '写第一道菜',
        newPath: '/recipe/new',
      },
)

const VIEW_KEY = 'cook:view-mode'
const viewMode = ref<'grid' | 'list'>(
  localStorage.getItem(VIEW_KEY) === 'list' ? 'list' : 'grid',
)
const showFilters = ref(false)
let searchTimer: ReturnType<typeof setTimeout> | undefined

type TabKey = 'all' | 'favorite' | 'cooked' | 'never'
const tabs: { key: TabKey; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'favorite', label: '收藏' },
  { key: 'cooked', label: '做过' },
  { key: 'never', label: '没做过' },
]

/** 当前分段不另存状态，直接由 store 推导：宽屏侧栏改筛选时这里也会跟着亮 */
const tab = computed<TabKey>(() => {
  if (favorite.value) return 'favorite'
  if (cooked.value === 'yes') return 'cooked'
  if (cooked.value === 'no') return 'never'
  return 'all'
})

const activeFilters = computed(
  () =>
    (category.value ? 1 : 0) +
    (tag.value ? 1 : 0) +
    (keyword.value.trim() ? 1 : 0) +
    (tab.value === 'all' ? 0 : 1),
)
const hasFilters = computed(
  () => Boolean(category.value || tag.value || keyword.value.trim()) || tab.value !== 'all',
)

// 首页 ↔ 烘焙两个入口共用组件，换模式就清空筛选、切 store 的 bake 口径再拉数据
watch(
  bakeMode,
  (isBake) => {
    bake.value = isBake ? 'yes' : 'no'
    keyword.value = ''
    category.value = ''
    tag.value = ''
    cooked.value = ''
    favorite.value = false
    void store.fetchCategories()
    void store.fetchRecipes()
  },
  { immediate: true },
)

// 统一防抖：搜索输入、点分类、切分段都只发一次请求
watch([keyword, category, tag, cooked, favorite], () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => void store.fetchRecipes(), 160)
})

onUnmounted(() => {
  if (searchTimer) clearTimeout(searchTimer)
  stopCookTimer()
  if (errorTimer) clearTimeout(errorTimer)
})

function setTab(key: TabKey) {
  favorite.value = key === 'favorite'
  cooked.value = key === 'cooked' ? 'yes' : key === 'never' ? 'no' : ''
}

function toggleView() {
  viewMode.value = viewMode.value === 'grid' ? 'list' : 'grid'
  localStorage.setItem(VIEW_KEY, viewMode.value)
}

function setCategory(name: string) {
  category.value = category.value === name ? '' : name
}

function setTag(name: string) {
  tag.value = tag.value === name ? '' : name
}

function clearFilters() {
  keyword.value = ''
  category.value = ''
  tag.value = ''
  setTab('all')
}

function detailPath(recipe: Recipe): string {
  return recipe.is_bake ? `/baking/${recipe.id}` : `/recipe/${recipe.id}`
}

function surprise() {
  if (!recipes.value.length) return
  const pick = recipes.value[Math.floor(Math.random() * recipes.value.length)]
  void router.push(detailPath(pick))
}

// ---------------------------------------------------------------------------
// 一键「做了」+ 5 秒撤销（借屯屯鼠的快捷出库）
// ---------------------------------------------------------------------------

const cookingId = ref(0)
const lastCook = ref<{ logId: number; title: string; left: number } | null>(null)
const actionError = ref('')
let cookTimer: ReturnType<typeof setInterval> | undefined
let errorTimer: ReturnType<typeof setTimeout> | undefined

function stopCookTimer() {
  if (cookTimer) clearInterval(cookTimer)
  cookTimer = undefined
}

function today(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

function flashError(text: string) {
  actionError.value = text
  if (errorTimer) clearTimeout(errorTimer)
  errorTimer = setTimeout(() => (actionError.value = ''), 3000)
}

async function quickCook(recipe: Recipe) {
  if (cookingId.value) return
  cookingId.value = recipe.id
  try {
    const log = await api.post<CookLog>(`/api/recipes/${recipe.id}/cook-logs`, {
      cooked_on: today(),
    })
    // 连点两次只给最近一次后悔的机会，避免撤销错
    stopCookTimer()
    lastCook.value = { logId: log.id, title: recipe.title, left: 5 }
    cookTimer = setInterval(() => {
      if (!lastCook.value) return
      lastCook.value.left -= 1
      if (lastCook.value.left <= 0) {
        stopCookTimer()
        lastCook.value = null
      }
    }, 1000)
    await store.fetchRecipes()
  } catch (err) {
    flashError(err instanceof Error ? err.message : '记录失败')
  } finally {
    cookingId.value = 0
  }
}

async function undoCook() {
  const pending = lastCook.value
  if (!pending) return
  // 先收起撤销条：连点两下不会撤两次
  lastCook.value = null
  stopCookTimer()
  try {
    await api.del(`/api/cook-logs/${pending.logId}`)
    await store.fetchRecipes()
  } catch (err) {
    flashError(err instanceof Error ? err.message : '撤销失败')
  }
}
</script>

<template>
  <div class="page home-page">
    <header class="home-head">
      <div>
        <h1>{{ copy.title }}</h1>
        <p class="muted">{{ copy.subtitle(recipes.length) }}</p>
      </div>
      <div class="home-tools">
        <button
          type="button"
          class="round-btn"
          :aria-label="viewMode === 'grid' ? '切换为列表' : '切换为网格'"
          @click="toggleView"
        >
          <svg v-if="viewMode === 'grid'" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 6h16M4 12h16M4 18h16" />
          </svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" />
          </svg>
        </button>
        <button
          type="button"
          class="round-btn"
          :class="{ 'is-on': showFilters || activeFilters }"
          aria-label="筛选标签"
          @click="showFilters = !showFilters"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 7h10M18 7h2M4 17h2M10 17h10M15 4v6M9 14v6" />
          </svg>
          <span v-if="activeFilters" class="dot"></span>
        </button>
      </div>
    </header>

    <div class="search-box">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="m16 16 4 4" />
      </svg>
      <input v-model="keyword" type="search" :placeholder="copy.search" />
      <button
        v-if="keyword"
        type="button"
        class="search-clear"
        aria-label="清空搜索"
        @click="keyword = ''"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </div>

    <!-- 分段筛选：在库 / 临期 / 过期 的同类交互，搬到食谱的状态上 -->
    <div class="segmented" role="tablist" aria-label="食谱状态">
      <button
        v-for="item in tabs"
        :key="item.key"
        type="button"
        role="tab"
        class="segment"
        :class="{ 'is-active': tab === item.key }"
        :aria-selected="tab === item.key"
        @click="setTab(item.key)"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="chip-scroll" role="tablist" aria-label="食谱分类">
      <button
        type="button"
        class="cat-chip"
        :class="{ 'is-active': !category }"
        @click="category = ''"
      >
        <CategoryIcon name="all" />
        全部
      </button>
      <button
        v-for="item in categories"
        :key="item.name"
        type="button"
        class="cat-chip"
        :class="{ 'is-active': category === item.name }"
        @click="setCategory(item.name)"
      >
        <CategoryIcon :name="item.name" />
        {{ item.name }}
        <span class="chip-num">{{ item.count }}</span>
      </button>
    </div>

    <Transition name="sheet">
      <div v-if="showFilters" class="filter-sheet">
        <div class="filter-head">
          <span>按标签筛选</span>
          <button v-if="hasFilters" type="button" class="text-btn" @click="clearFilters">
            清空
          </button>
        </div>
        <div v-if="allTags.length" class="chip-row">
          <button
            v-for="item in allTags"
            :key="item"
            type="button"
            class="tag-chip"
            :class="{ 'is-active': tag === item }"
            @click="setTag(item)"
          >
            #{{ item }}
          </button>
        </div>
        <p v-else class="muted">给食谱打上标签后，就能在这里快速筛选。</p>
      </div>
    </Transition>

    <button type="button" class="lucky-card" :disabled="!recipes.length" @click="surprise">
      <span class="lucky-icon">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5" />
        </svg>
      </span>
      <span class="lucky-text">
        <strong>选择困难？</strong>
        <small>{{ copy.luckySmall }}</small>
      </span>
      <svg class="lucky-go" viewBox="0 0 24 24" aria-hidden="true">
        <path d="m9 5 7 7-7 7" />
      </svg>
    </button>

    <p v-if="error" class="flash flash-error">{{ error }}</p>

    <div v-if="loading" class="recipe-grid is-grid" aria-label="加载中">
      <div v-for="n in 6" :key="n" class="skeleton-card">
        <div class="skeleton-photo"></div>
        <div class="skeleton-line"></div>
        <div class="skeleton-line short"></div>
      </div>
    </div>

    <div v-else-if="!recipes.length" class="empty">
      <span class="empty-plate" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="8" />
          <circle cx="12" cy="12" r="3.5" />
        </svg>
      </span>
      <p>{{ hasFilters ? copy.noMatch : copy.empty }}</p>
      <button v-if="hasFilters" type="button" class="btn btn-ghost" @click="clearFilters">
        清空筛选
      </button>
      <RouterLink v-else :to="copy.newPath" class="btn btn-primary">{{ copy.emptyCta }}</RouterLink>
    </div>

    <div v-else class="recipe-grid" :class="`is-${viewMode}`">
      <RecipeCard
        v-for="recipe in recipes"
        :key="recipe.id"
        :recipe="recipe"
        :variant="viewMode"
        :cooking="cookingId === recipe.id"
        @cook="quickCook"
      />
    </div>

    <!-- 快捷打卡的撤销条：压在底部导航上方，5 秒后自己消失 -->
    <div v-if="lastCook" class="undo-bar" role="status" aria-live="polite">
      <span class="undo-text">已记下「{{ lastCook.title }}」</span>
      <button type="button" class="undo-btn" @click="undoCook">
        撤销（{{ lastCook.left }}）
      </button>
    </div>
    <div v-else-if="actionError" class="undo-bar undo-bar-error" role="status">
      <span class="undo-text">{{ actionError }}</span>
    </div>
  </div>
</template>
