/**
 * 路由表。两个一级页面（列表、详情）+ 一个全屏表单页。
 *
 * 【加页面】建 src/views/XxxView.vue → 在这里加一条懒加载路由。
 * meta.hideChrome 用来在表单页隐藏顶部品牌栏，避免误点跳走。
 */
import { createRouter, createWebHistory } from 'vue-router'

import { INGRESS_PREFIX } from '@/utils/base'

const router = createRouter({
  // ingress 面板下页面前缀是 /api/hassio_ingress/<token>，
  // 路由 base 必须跟着走，否则点一下 tab 就跳到 HA Core 的路径上去了。
  history: createWebHistory(INGRESS_PREFIX || '/'),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/views/HomeView.vue'),
      meta: { title: '我的食谱' },
    },
    {
      // 静态路径放前面，避免被 /recipe/:id 当成 id="new"
      path: '/recipe/new',
      name: 'recipe-new',
      component: () => import('@/views/RecipeEditView.vue'),
      meta: { title: '写食谱', hideChrome: true, hideTab: true },
    },
    {
      path: '/calendar',
      name: 'calendar',
      component: () => import('@/views/CalendarView.vue'),
      meta: { title: '美食日历', hideChrome: true },
    },
    {
      path: '/stickers',
      name: 'stickers',
      component: () => import('@/views/StickersView.vue'),
      meta: { title: '贴纸墙', hideChrome: true },
    },
    {
      // 联动「屯屯鼠」：拿在库食材反查能做哪道菜
      path: '/kitchen',
      name: 'kitchen',
      component: () => import('@/views/KitchenView.vue'),
      meta: { title: '能做啥', hideChrome: true },
    },
    {
      path: '/recipe/:id',
      name: 'recipe-detail',
      component: () => import('@/views/RecipeDetailView.vue'),
      meta: { title: '食谱详情', hideTab: true, hideChrome: true },
    },
    {
      path: '/recipe/:id/edit',
      name: 'recipe-edit',
      component: () => import('@/views/RecipeEditView.vue'),
      meta: { title: '编辑食谱', hideChrome: true, hideTab: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((to) => {
  const title = to.meta.title as string | undefined
  document.title = title ? `${title} · 我的食谱` : '我的食谱'
})

export default router
