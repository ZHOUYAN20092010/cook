<!--
  咖啡 / 调酒列表：两个模块共用一个视图，靠路由 meta.kind 区分。
  - 顶部标题与文案跟着模块变；
  - 搜索、做法筛选、只看收藏都在前端过滤（个人配方量小，点一下立刻出结果）；
  - 新建入口同时有页内按钮、侧栏底部按钮和悬浮 +。
-->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import CategoryIcon from '@/components/CategoryIcon.vue'
import DrinkCard from '@/components/DrinkCard.vue'
import { api } from '@/api/client'
import { methodsFor } from '@/data/drinkOptions'
import type { Drink, DrinkKind } from '@/types'

const route = useRoute()
const kind = computed<DrinkKind>(() => (route.meta.kind === 'cocktail' ? 'cocktail' : 'coffee'))

const drinks = ref<Drink[]>([])
const keyword = ref('')
const method = ref('')
const favoriteOnly = ref(false)
const loading = ref(true)
const error = ref('')

const copy = computed(() =>
  kind.value === 'coffee'
    ? {
        kicker: 'COFFEE · 手冲与意式',
        title: '今天冲哪一杯？',
        subtitle: (total: number, fav: number) => `共 ${total} 杯咖啡配方 · 收藏 ${fav} 杯`,
        search: '搜咖啡名、豆子或风味',
        newLabel: '写一杯咖啡',
        newPath: '/coffee/new',
        empty: '还没有咖啡配方，先记下第一杯吧',
        emptyCta: '写第一杯咖啡',
        emptyIcon: 'M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 9h2a2.5 2.5 0 0 1 0 5h-2M8 3v2M12 3v2',
      }
    : {
        kicker: 'COCKTAIL · 摇与搅',
        title: '今晚调哪一杯？',
        subtitle: (total: number, fav: number) => `共 ${total} 杯调酒配方 · 收藏 ${fav} 杯`,
        search: '搜酒名、基酒或风味',
        newLabel: '记一杯调酒',
        newPath: '/cocktails/new',
        empty: '还没有调酒配方，调出第一杯吧',
        emptyCta: '记第一杯调酒',
        emptyIcon: 'M5 4h14l-7 9zM12 13v7M8 20h8M7 7h10',
      },
)

async function load() {
  loading.value = true
  error.value = ''
  try {
    drinks.value = await api.get<Drink[]>(`/api/drinks?kind=${kind.value}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
    drinks.value = []
  } finally {
    loading.value = false
  }
}

// 从咖啡 / 调酒之间切换时组件可能复用，换模块就清空筛选再拉数据
watch(
  kind,
  () => {
    keyword.value = ''
    method.value = ''
    favoriteOnly.value = false
    void load()
  },
  { immediate: true },
)

/** 做法候选：预设顺序在前，库里自定义的做法排在后面 */
const methods = computed(() => {
  const order = methodsFor(kind.value)
  const present = Array.from(new Set(drinks.value.map((d) => d.method).filter(Boolean)))
  return present.sort((a, b) => {
    const ia = order.indexOf(a)
    const ib = order.indexOf(b)
    if (ia !== -1 && ib !== -1) return ia - ib
    if (ia !== -1) return -1
    if (ib !== -1) return 1
    return a.localeCompare(b, 'zh-CN')
  })
})

const favoriteCount = computed(() => drinks.value.filter((d) => d.favorite).length)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return drinks.value.filter((drink) => {
    if (favoriteOnly.value && !drink.favorite) return false
    if (method.value && drink.method !== method.value) return false
    if (!kw) return true
    const haystack = [
      drink.title,
      drink.method,
      drink.beans,
      drink.base,
      drink.ingredients,
      drink.tags.join(' '),
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(kw)
  })
})

const hasFilters = computed(
  () => Boolean(keyword.value.trim() || method.value || favoriteOnly.value),
)

function clearFilters() {
  keyword.value = ''
  method.value = ''
  favoriteOnly.value = false
}
</script>

<template>
  <div class="page drink-list-page" :class="`is-${kind}`">
    <header class="drink-head">
      <div>
        <p class="page-kicker">{{ copy.kicker }}</p>
        <h1>{{ copy.title }}</h1>
        <p class="muted">{{ copy.subtitle(drinks.length, favoriteCount) }}</p>
      </div>
      <RouterLink :to="copy.newPath" class="btn btn-primary btn-sm drink-new-btn">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        {{ copy.newLabel }}
      </RouterLink>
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

    <div class="chip-scroll" role="tablist" :aria-label="kind === 'coffee' ? '咖啡做法' : '调酒做法'">
      <button type="button" class="cat-chip" :class="{ 'is-active': !method }" @click="method = ''">
        <CategoryIcon :name="kind" />
        全部
      </button>
      <button
        type="button"
        class="cat-chip drink-fav-chip"
        :class="{ 'is-active': favoriteOnly }"
        :aria-pressed="favoriteOnly"
        @click="favoriteOnly = !favoriteOnly"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
        </svg>
        收藏
        <span v-if="favoriteCount" class="chip-num">{{ favoriteCount }}</span>
      </button>
      <button
        v-for="item in methods"
        :key="item"
        type="button"
        class="cat-chip"
        :class="{ 'is-active': method === item }"
        @click="method = method === item ? '' : item"
      >
        {{ item }}
      </button>
    </div>

    <p v-if="error" class="flash flash-error">{{ error }}</p>

    <div v-if="loading" class="recipe-grid is-grid" aria-label="加载中">
      <div v-for="n in 6" :key="n" class="skeleton-card">
        <div class="skeleton-photo"></div>
        <div class="skeleton-line"></div>
        <div class="skeleton-line short"></div>
      </div>
    </div>

    <div v-else-if="!filtered.length" class="empty">
      <span class="empty-plate" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <path :d="copy.emptyIcon" />
        </svg>
      </span>
      <p>{{ hasFilters ? '没有找到匹配的配方' : copy.empty }}</p>
      <button v-if="hasFilters" type="button" class="btn btn-ghost" @click="clearFilters">
        清空筛选
      </button>
      <RouterLink v-else :to="copy.newPath" class="btn btn-primary">{{ copy.emptyCta }}</RouterLink>
    </div>

    <div v-else class="recipe-grid is-grid">
      <DrinkCard v-for="drink in filtered" :key="drink.id" :drink="drink" />
    </div>
  </div>
</template>
