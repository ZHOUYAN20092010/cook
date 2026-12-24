/** 应用入口：装 Pinia、装 Router、挂全局样式、挂载。 */
import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './style.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

// 嵌入 HA 时可以直接指定落地页：?tab=home|calendar|stickers
const TAB_ROUTES: Record<string, string> = {
  home: '/',
  calendar: '/calendar',
  stickers: '/stickers',
}
const entry = TAB_ROUTES[new URLSearchParams(location.search).get('tab') ?? '']
if (entry && entry !== location.pathname) {
  void router.replace(entry)
}

app.mount('#app')

/**
 * 是否嵌在 HA 的 ingress 面板（iframe）里。
 *
 * HA 侧边栏面板（ingress）和仪表盘 iframe 卡片里，页面都套在 HA 自己的
 * iframe 中，顶部状态栏和 HA 顶栏已由外层让开；但 iOS 在 iframe 里仍会把
 * env(safe-area-inset-top) 报成刘海高度（约 59px），照着它留白顶部会多出
 * 一大块空白。打上 is-embedded 后，style.css 把顶部安全区（--safe-top）
 * 按 0 处理；普通浏览器直开（顶层页面）不受影响。
 */
if (window.self !== window.top) {
  document.documentElement.classList.add('is-embedded')
}
