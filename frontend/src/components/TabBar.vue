<!-- 底部三栏导航：食谱 / 日历 / 贴纸墙。 -->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()

const tabs = [
  { to: '/', label: '食谱', icon: 'M4 5.5h16M4 12h16M4 18.5h10' },
  {
    // 蛋糕：烘焙
    to: '/baking',
    label: '烘焙',
    icon: 'M5 20h14M6 20v-6h12v6M8 14v-4h8v4M12 3v3M9 6h6',
  },
  {
    // 咖啡杯
    to: '/coffee',
    label: '咖啡',
    icon: 'M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 9h2a2.5 2.5 0 0 1 0 5h-2M8 3v2M12 3v2',
  },
  {
    // 马天尼杯
    to: '/cocktails',
    label: '调酒',
    icon: 'M5 4h14l-7 9zM12 13v7M8 20h8M7 7h10',
  },
  {
    to: '/kitchen',
    label: '能做啥',
    icon: 'M7 3v7a2 2 0 0 0 4 0V3M9 10v11M17 3c-1.7 0-3 2.2-3 4.5s1.3 4.5 3 4.5v9',
  },
  {
    to: '/calendar',
    label: '日历',
    icon: 'M7 3v3M17 3v3M4.5 9h15M5.5 5h13a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-13a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z',
  },
  {
    to: '/stickers',
    label: '贴纸墙',
    icon: 'M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z',
  },
]

const active = computed(() => {
  const path = route.path
  if (path === '/coffee' || path.startsWith('/coffee/')) return '/coffee'
  if (path === '/cocktails' || path.startsWith('/cocktails/')) return '/cocktails'
  if (path === '/baking' || path.startsWith('/baking/')) return '/baking'
  const name = String(route.name ?? '')
  if (name.startsWith('recipe-')) return '/'
  return path
})
</script>

<template>
  <nav class="tabbar" aria-label="主导航">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.to"
      :to="tab.to"
      class="tab"
      :class="{ 'is-active': active === tab.to }"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path :d="tab.icon" />
      </svg>
      <span>{{ tab.label }}</span>
    </RouterLink>
  </nav>
</template>
