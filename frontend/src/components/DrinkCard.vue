<!--
  咖啡 / 调酒卡片：沿用食谱的白边贴纸照片，右上/左下显示关键参数与评分。
  咖啡标粉水比（没有就标水温），调酒标酒精度（没有就标基酒）。
-->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { assetUrl } from '@/utils/base'
import type { Drink } from '@/types'

const props = withDefaults(defineProps<{ drink: Drink; variant?: 'grid' | 'list' }>(), {
  variant: 'grid',
})

const link = computed(() => {
  const base = props.drink.kind === 'coffee' ? '/coffee' : '/cocktails'
  return `${base}/${props.drink.id}`
})

const initial = computed(
  () => props.drink.title.trim().slice(0, 1) || (props.drink.kind === 'coffee' ? '咖' : '酒'),
)

const badge = computed(() => {
  const d = props.drink
  if (d.kind === 'coffee') {
    if (d.ratio > 0) return `1:${d.ratio}`
    if (d.temp_c > 0) return `${d.temp_c}℃`
    return d.method || '咖啡'
  }
  if (d.abv > 0) return `${d.abv}% vol`
  return d.base || d.method || '调酒'
})

const meta = computed(() => {
  const d = props.drink
  const parts: string[] = []
  if (d.method) parts.push(d.method)
  if (d.kind === 'coffee') {
    if (d.beans) parts.push(d.beans)
    else if (d.roast) parts.push(d.roast)
  } else {
    if (d.base) parts.push(d.base)
    if (d.glass) parts.push(d.glass)
  }
  return parts.join(' · ')
})

const tags = computed(() => props.drink.tags.slice(0, 3))
</script>

<template>
  <div class="recipe-cell drink-cell" :class="[`is-${variant}`, `is-${drink.kind}`]">
    <RouterLink :to="link" class="recipe-card" :class="`is-${variant}`">
      <div class="dish-photo">
        <img v-if="drink.image" :src="assetUrl(drink.image)" :alt="drink.title" loading="lazy" />
        <span v-else class="dish-placeholder">{{ initial }}</span>
        <span class="drink-badge">{{ badge }}</span>
      </div>

      <div class="dish-info">
        <h3 class="dish-title">
          <svg v-if="drink.favorite" class="title-fav" viewBox="0 0 24 24" aria-label="已收藏">
            <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
          </svg>
          {{ drink.title }}
        </h3>
        <p v-if="meta" class="dish-meta">{{ meta }}</p>
        <div v-if="drink.rating" class="drink-stars" :aria-label="`评分 ${drink.rating} 星`">
          <svg
            v-for="n in 5"
            :key="n"
            viewBox="0 0 24 24"
            :class="{ 'is-off': n > drink.rating }"
            aria-hidden="true"
          >
            <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
          </svg>
        </div>
        <div v-if="variant === 'list' && tags.length" class="tag-row">
          <span v-for="item in tags" :key="item" class="mini-tag">#{{ item }}</span>
        </div>
      </div>
    </RouterLink>
  </div>
</template>
