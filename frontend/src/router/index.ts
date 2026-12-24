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
    /* ---- 烘焙模块：入口独立，数据仍在 recipes（meta.bake 让复用页面切到烘焙模式） ---- */
    {
      path: '/baking',
      name: 'baking',
      component: () => import('@/views/HomeView.vue'),
      meta: { title: '烘焙', bake: true },
    },
    {
      path: '/baking/new',
      name: 'baking-new',
      component: () => import('@/views/RecipeEditView.vue'),
      meta: { title: '写烘焙方子', hideChrome: true, hideTab: true, bake: true },
    },
    {
      path: '/baking/:id',
      name: 'baking-detail',
      component: () => import('@/views/RecipeDetailView.vue'),
      meta: { title: '烘焙详情', hideChrome: true, hideTab: true, bake: true },
    },
    {
      path: '/baking/:id/edit',
      name: 'baking-edit',
      component: () => import('@/views/RecipeEditView.vue'),
      meta: { title: '编辑烘焙方子', hideChrome: true, hideTab: true, bake: true },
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
    /* ---- 咖啡模块：列表 / 新建 / 详情 / 编辑（静态子路径放在 :id 前） ---- */
    {
      path: '/coffee',
      name: 'coffee',
      component: () => import('@/views/DrinkListView.vue'),
      meta: { title: '咖啡', kind: 'coffee' },
    },
    {
      path: '/coffee/new',
      name: 'coffee-new',
      component: () => import('@/views/DrinkEditView.vue'),
      meta: { title: '写咖啡配方', hideChrome: true, hideTab: true, kind: 'coffee' },
    },
    {
      path: '/coffee/:id',
      name: 'coffee-detail',
      component: () => import('@/views/DrinkDetailView.vue'),
      meta: { title: '咖啡配方', hideChrome: true, hideTab: true, kind: 'coffee' },
    },
    {
      path: '/coffee/:id/edit',
      name: 'coffee-edit',
      component: () => import('@/views/DrinkEditView.vue'),
      meta: { title: '编辑咖啡配方', hideChrome: true, hideTab: true, kind: 'coffee' },
    },
    /* ---- 调酒模块 ---- */
    {
      path: '/cocktails',
      name: 'cocktails',
      component: () => import('@/views/DrinkListView.vue'),
      meta: { title: '调酒', kind: 'cocktail' },
    },
    {
      path: '/cocktails/new',
      name: 'cocktails-new',
      component: () => import('@/views/DrinkEditView.vue'),
      meta: { title: '记调酒配方', hideChrome: true, hideTab: true, kind: 'cocktail' },
    },
    {
      path: '/cocktails/:id',
      name: 'cocktails-detail',
      component: () => import('@/views/DrinkDetailView.vue'),
      meta: { title: '调酒配方', hideChrome: true, hideTab: true, kind: 'cocktail' },
    },
    {
      path: '/cocktails/:id/edit',
      name: 'cocktails-edit',
      component: () => import('@/views/DrinkEditView.vue'),
      meta: { title: '编辑调酒配方', hideChrome: true, hideTab: true, kind: 'cocktail' },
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
