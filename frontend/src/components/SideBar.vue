<!--
  左侧栏（照「屯屯鼠」的形态做的）：
  - ≥1100px：常驻在左侧，sticky，底部 tab 栏隐去；
  - <1100px：fixed 抽屉，由 App.vue 传 open 控制滑出，点遮罩或选完一项自动收起。

  三段各管一个维度，别混：
  - 浏览 → 各模块入口（食谱 / 烘焙 / 咖啡 / 调酒 / 能做啥 / 日历 / 贴纸墙），高亮跟着当前路由走；
  - 状态 → 全部 / 收藏 / 做过 / 没做过，改的是 store 里的 favorite / cooked；
  - 分类 → 改 store 里的 category，计数来自 /api/categories。

  状态和分类只作用于食谱页：在日历页点「做过」会先跳回首页，
  否则只是 store 变了、界面不动，用户会以为侧栏坏了；
  咖啡 / 调酒 / 烘焙模块只看浏览列表，这两段在那边隐藏，免得显示一堆食谱的 0。
-->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { useRecipesStore } from '@/stores/recipes'
import type { Stats } from '@/types'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const route = useRoute()
const router = useRouter()
const store = useRecipesStore()
const { categories, category, favorite, cooked } = storeToRefs(store)

/**
 * 计数只做装饰：拉不到就退化成 0，不能因为统计接口出错把侧栏搞崩。
 * 食谱列表每次变化（新建 / 删除 / 打卡）都重算一次，所以从编辑页回来数字是对的。
 */
const stats = ref<Stats | null>(null)
let refreshTimer: ReturnType<typeof setTimeout> | undefined

async function refreshStats() {
  try {
    stats.value = await api.get<Stats>('/api/stats')
  } catch {
    /* 计数失败不影响导航 */
  }
}

function scheduleRefresh() {
  if (refreshTimer) clearTimeout(refreshTimer)
  refreshTimer = setTimeout(() => {
    void refreshStats()
    void store.fetchCategories()
  }, 400)
}

onMounted(() => {
  if (!categories.value.length) void store.fetchCategories()
  void refreshStats()
})

onUnmounted(() => {
  if (refreshTimer) clearTimeout(refreshTimer)
})

// 列表变了、或者换了页面（比如新建完回到列表）都推迟一点重算，
// 避免连续筛选时连发几次请求；咖啡 / 调酒的计数也能及时更新
watch(() => store.recipes, scheduleRefresh)
watch(() => route.fullPath, scheduleRefresh)

interface NavItem {
  to: string
  label: string
  icon: string
  count?: number
}

const navs = computed<NavItem[]>(() => [
  { to: '/', label: '食谱', icon: 'M4 5.5h16M4 12h16M4 18.5h10', count: stats.value?.recipes ?? 0 },
  {
    // 蛋糕：烘焙（和食谱共用数据表，计数单独算）
    to: '/baking',
    label: '烘焙',
    icon: 'M5 20h14M6 20v-6h12v6M8 14v-4h8v4M12 3v3M9 6h6',
    count: stats.value?.baking ?? 0,
  },
  {
    // 咖啡杯
    to: '/coffee',
    label: '咖啡',
    icon: 'M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 9h2a2.5 2.5 0 0 1 0 5h-2M8 3v2M12 3v2',
    count: stats.value?.coffee ?? 0,
  },
  {
    // 马天尼杯
    to: '/cocktails',
    label: '调酒',
    icon: 'M5 4h14l-7 9zM12 13v7M8 20h8M7 7h10',
    count: stats.value?.cocktails ?? 0,
  },
  {
    // 叉勺：能做啥（联动屯屯鼠的在库食材）
    to: '/kitchen',
    label: '能做啥',
    icon: 'M7 3v7a2 2 0 0 0 4 0V3M9 10v11M17 3c-1.7 0-3 2.2-3 4.5s1.3 4.5 3 4.5v9',
  },
  {
    to: '/calendar',
    label: '美食日历',
    icon: 'M7 3v3M17 3v3M4.5 9h15M5.5 5h13a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z',
  },
  {
    to: '/stickers',
    label: '贴纸墙',
    icon: 'M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z',
  },
])

/** 当前所在页；食谱 / 咖啡 / 调酒的详情和表单页都归到对应列表 */
const activeNav = computed(() => {
  const path = route.path
  if (path === '/coffee' || path.startsWith('/coffee/')) return '/coffee'
  if (path === '/cocktails' || path.startsWith('/cocktails/')) return '/cocktails'
  if (path === '/baking' || path.startsWith('/baking/')) return '/baking'
  const name = String(route.name ?? '')
  if (name.startsWith('recipe-')) return '/'
  return path
})

/** 侧栏底部的新建入口：跟着当前模块走，写咖啡 / 记调酒 / 写菜 */
const newAction = computed(() => {
  const path = route.path
  if (path === '/coffee' || path.startsWith('/coffee/')) {
    return { to: '/coffee/new', label: '写一杯咖啡' }
  }
  if (path === '/cocktails' || path.startsWith('/cocktails/')) {
    return { to: '/cocktails/new', label: '记一杯调酒' }
  }
  if (path === '/baking' || path.startsWith('/baking/')) {
    return { to: '/baking/new', label: '记一个烘焙' }
  }
  return { to: '/recipe/new', label: '写一道新菜' }
})

const isDrinkModule = computed(
  () =>
    activeNav.value === '/coffee' ||
    activeNav.value === '/cocktails' ||
    activeNav.value === '/baking',
)

const tip = computed(() => {
  const path = route.path
  if (path === '/coffee' || path.startsWith('/coffee/')) {
    return '填了粉量和水量，粉水比会自动算好；评分点星星就行。'
  }
  if (path === '/cocktails' || path.startsWith('/cocktails/')) {
    return '配方一行一样，例如「金酒 45ml」，出品前逐项勾掉更顺手。'
  }
  if (path === '/baking' || path.startsWith('/baking/')) {
    return '填好模具、上下火温度和烘烤时间，卡片上会直接显示；烘焙也算进能做啥和日历。'
  }
  return '卡片右上角点「做了」，日历和贴纸墙都会自动留痕。'
})

type StatusKey = 'all' | 'favorite' | 'cooked' | 'never'

const activeStatus = computed<StatusKey>(() => {
  if (favorite.value) return 'favorite'
  if (cooked.value === 'yes') return 'cooked'
  if (cooked.value === 'no') return 'never'
  return 'all'
})

const statuses = computed<{ key: StatusKey; label: string; count: number }[]>(() => [
  { key: 'all', label: '全部', count: stats.value?.recipes ?? 0 },
  { key: 'favorite', label: '收藏', count: stats.value?.favorites ?? 0 },
  { key: 'cooked', label: '做过', count: stats.value?.cooked ?? 0 },
  { key: 'never', label: '没做过', count: stats.value?.uncooked ?? 0 },
])

async function pickStatus(key: StatusKey) {
  favorite.value = key === 'favorite'
  cooked.value = key === 'cooked' ? 'yes' : key === 'never' ? 'no' : ''
  if (route.path !== '/') await router.push('/')
  emit('close')
}

async function pickCategory(name: string) {
  // 再点一次当前分类＝取消筛选
  category.value = category.value === name ? '' : name
  if (route.path !== '/') await router.push('/')
  emit('close')
}
</script>

<template>
  <aside class="app-side" :class="{ 'is-open': open }" aria-label="侧栏导航">
    <div class="side-head">
      <RouterLink to="/" class="side-brand">
        食记
        <small>记做法 · 留味道</small>
      </RouterLink>
      <button class="side-close" type="button" aria-label="收起侧栏" @click="emit('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </div>

    <div class="side-scroll">
      <p class="side-section">浏览</p>
      <nav class="side-nav">
        <RouterLink
          v-for="item in navs"
          :key="item.to"
          :to="item.to"
          class="side-item"
          :class="{ 'is-active': activeNav === item.to }"
        >
          <svg class="side-ico" viewBox="0 0 24 24" aria-hidden="true">
            <path :d="item.icon" />
          </svg>
          <span class="side-name">{{ item.label }}</span>
          <span v-if="item.count !== undefined" class="side-count">{{ item.count }}</span>
        </RouterLink>
      </nav>

      <template v-if="!isDrinkModule">
        <p class="side-section">状态</p>
        <nav class="side-nav">
          <button
            v-for="item in statuses"
            :key="item.key"
            type="button"
            class="side-item"
            :class="{ 'is-active': activeStatus === item.key }"
            :aria-pressed="activeStatus === item.key"
            @click="pickStatus(item.key)"
          >
            <span class="side-name">{{ item.label }}</span>
            <span class="side-count">{{ item.count }}</span>
          </button>
        </nav>

        <p class="side-section">分类</p>
        <nav class="side-nav">
          <button
            type="button"
            class="side-item"
            :class="{ 'is-active': !category }"
            @click="pickCategory('')"
          >
            <span class="side-name">全部分类</span>
            <span class="side-count">{{ stats?.recipes ?? 0 }}</span>
          </button>
          <button
            v-for="item in categories"
            :key="item.name"
            type="button"
            class="side-item"
            :class="{ 'is-active': category === item.name }"
            @click="pickCategory(item.name)"
          >
            <span class="side-name">{{ item.name }}</span>
            <span class="side-count">{{ item.count }}</span>
          </button>
          <p v-if="!categories.length" class="side-empty">还没有分类，写菜时填一个就有了。</p>
        </nav>
      </template>
    </div>

    <!-- 底部固定：新建入口 + 小提示。flex:0 0 auto 不能省，否则列表一长它会被压扁 -->
    <div class="side-bottom">
      <RouterLink :to="newAction.to" class="side-new-btn" @click="emit('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        {{ newAction.label }}
      </RouterLink>
      <p class="side-tip">{{ tip }}</p>
    </div>
  </aside>
</template>
