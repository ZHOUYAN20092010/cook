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
