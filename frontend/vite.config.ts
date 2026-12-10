import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  // 资源用相对路径（./assets/xxx.js），配合 index.html 里的 <base href="/">
  // 同一份产物才能同时跑在「根路径直连」和「/api/hassio_ingress/<token>/」下。
  // 只写 '/' 的话，ingress 里会去 HA Core 根下找资源，直接白屏。
  base: './',
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8101',
        changeOrigin: true,
      },
      // 封面图由后端从 backend/data/media 托管，开发时也要转发
      '/media': {
        target: 'http://127.0.0.1:8101',
        changeOrigin: true,
      },
    },
  },
})
