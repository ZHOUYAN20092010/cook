<!--
  应用外壳：左侧栏 + 内容列（照「屯屯鼠」的双列结构）。

  - 宽屏（≥1100px）：侧栏常驻左侧，顶部品牌栏和底部 tab 栏都隐藏，
    品牌挪进侧栏；写菜用侧栏底部的「写一道新菜」。
  - 窄屏：侧栏变抽屉，左上角胶囊按钮唤出，遮罩点击或选完一项自动关；
    底部 tab 栏和右下角悬浮 + 保留。

  宽窄只由 CSS 决定，组件不判断屏宽（和屯屯鼠同一套做法）。
-->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

import SideBar from '@/components/SideBar.vue'
import TabBar from '@/components/TabBar.vue'

const route = useRoute()
const showChrome = computed(() => !route.meta.hideChrome)
const showTab = computed(() => !route.meta.hideTab)

/** 悬浮 + 写什么：在咖啡 / 调酒模块里新增对应配方，其余页面写食谱 */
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

const sideOpen = ref(false)
const closeSide = () => (sideOpen.value = false)

// 换页自动收起抽屉，否则从首页跳详情后抽屉还悬在上面
watch(() => route.fullPath, closeSide)

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') closeSide()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="app-shell">
    <SideBar v-if="showTab" :open="sideOpen" @close="closeSide" />

    <div class="app-col">
      <header v-if="showChrome" class="topbar">
        <div class="topbar-left">
          <button
            v-if="showTab"
            type="button"
            class="side-toggle"
            aria-label="打开侧栏"
            @click="sideOpen = true"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 6.5h16M4 12h16M4 17.5h10" />
            </svg>
          </button>
          <RouterLink to="/" class="brand">食记</RouterLink>
        </div>
        <span class="brand-hint">记做法 · 留味道</span>
      </header>

      <main class="app-main" :class="{ 'with-tab': showTab, 'no-chrome': !showChrome }">
        <RouterView />
      </main>
    </div>

    <TabBar v-if="showTab" />

    <RouterLink v-if="showTab" :to="newAction.to" class="fab" :aria-label="newAction.label">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 5v14M5 12h14" />
      </svg>
    </RouterLink>

    <Transition name="mask">
      <div v-if="sideOpen" class="side-mask" @click="closeSide"></div>
    </Transition>
  </div>
</template>
