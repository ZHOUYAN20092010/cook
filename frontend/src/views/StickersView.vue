<!-- 贴纸墙：收藏的食谱像集邮一样排开，附做菜次数。 -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import { assetUrl } from '@/utils/base'
import type { Recipe, Stats } from '@/types'

const stickers = ref<Recipe[]>([])
const stats = ref<Stats | null>(null)
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const [items, summary] = await Promise.all([
      api.get<Recipe[]>('/api/recipes?favorite=1'),
      api.get<Stats>('/api/stats'),
    ])
    stickers.value = items
    stats.value = summary
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page">
    <section class="sticker-hero">
      <p class="page-kicker">收藏的味道</p>
      <h1>美食贴纸墙</h1>
      <p>把喜欢的味道收进来，慢慢攒成自己的一本集邮册。</p>
      <div class="sticker-stats">
        <div>
          <strong>{{ stats ? stats.recipes + stats.baking : '—' }}</strong><span>食谱</span>
        </div>
        <div><strong>{{ stats?.cooks ?? '—' }}</strong><span>做过</span></div>
        <div><strong>{{ stickers.length || '—' }}</strong><span>贴纸</span></div>
      </div>
    </section>

    <p v-if="error" class="flash flash-error">{{ error }}</p>
    <div v-else-if="loading" class="empty">加载中…</div>

    <div v-else-if="stickers.length" class="sticker-grid">
      <RouterLink
        v-for="(item, index) in stickers"
        :key="item.id"
        :to="item.is_bake ? `/baking/${item.id}` : `/recipe/${item.id}`"
        class="sticker-card"
        :class="`tone-${index % 4}`"
      >
        <div class="sticker-photo">
          <img v-if="item.image" :src="assetUrl(item.image)" :alt="item.title" loading="lazy" />
          <span v-else>{{ item.title.slice(0, 1) }}</span>
        </div>
        <div class="sticker-caption">
          <strong>{{ item.title }}</strong>
          <small>做过 {{ item.cook_count }} 次</small>
        </div>
      </RouterLink>
    </div>

    <div v-else class="empty">
      <p>贴纸墙还是空的。去食谱详情点一下「收藏」吧。</p>
      <RouterLink to="/" class="btn btn-primary">去看看食谱</RouterLink>
    </div>
  </div>
</template>
