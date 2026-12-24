<!--
  食谱卡片：Foodii 式白边贴纸照片 + 屯屯鼠式的快捷操作。
  「做了」按钮放在链接外面（a 里不能套 button），点它直接记一次做菜，
  由首页弹 5 秒撤销条兜底。
-->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { assetUrl } from '@/utils/base'
import type { Recipe } from '@/types'

const props = withDefaults(
  defineProps<{ recipe: Recipe; variant?: 'grid' | 'list'; cooking?: boolean }>(),
  { variant: 'grid', cooking: false },
)

const emit = defineEmits<{ cook: [recipe: Recipe] }>()

const initial = computed(() => props.recipe.title.trim().slice(0, 1) || '食')
const totalTime = computed(
  () =>
    props.recipe.prep_minutes +
    (props.recipe.is_bake ? props.recipe.bake_minutes : props.recipe.cook_minutes),
)
const meta = computed(() => {
  const parts: string[] = []
  if (props.recipe.category) parts.push(props.recipe.category)
  if (props.recipe.is_bake) {
    // 烘焙：卡片下方放模具和份数，温度 / 时间交给照片角标
    if (props.recipe.bake_tin) parts.push(props.recipe.bake_tin)
    if (props.recipe.servings) parts.push(`${props.recipe.servings} 份`)
    return parts.join(' · ')
  }
  if (totalTime.value) parts.push(`${totalTime.value} 分钟`)
  if (props.recipe.servings) parts.push(`${props.recipe.servings} 份`)
  return parts.join(' · ')
})
/** 烘焙照片左下角角标：160℃ · 45 分钟（和咖啡的粉水比角标同一位置） */
const bakeBadge = computed(() => {
  if (!props.recipe.is_bake) return ''
  const parts: string[] = []
  if (props.recipe.bake_temp_c) parts.push(`${props.recipe.bake_temp_c}℃`)
  if (props.recipe.bake_minutes) parts.push(`${props.recipe.bake_minutes} 分钟`)
  return parts.join(' · ')
})
const detailPath = computed(() =>
  props.recipe.is_bake ? `/baking/${props.recipe.id}` : `/recipe/${props.recipe.id}`,
)
</script>

<template>
  <div class="recipe-cell" :class="[`is-${variant}`, { 'has-image': Boolean(recipe.image) }]">
    <RouterLink :to="detailPath" class="recipe-card" :class="`is-${variant}`">
      <div class="dish-photo" :class="{ 'is-bake': recipe.is_bake }">
        <img v-if="recipe.image" :src="assetUrl(recipe.image)" :alt="recipe.title" loading="lazy" />
        <span v-else class="dish-placeholder">{{ initial }}</span>
        <span v-if="bakeBadge" class="bake-badge">{{ bakeBadge }}</span>
        <span v-if="recipe.cook_count" class="dish-count">做过 {{ recipe.cook_count }} 次</span>
      </div>

      <div class="dish-info">
        <h3 class="dish-title">
          <svg v-if="recipe.favorite" class="title-fav" viewBox="0 0 24 24" aria-label="已收藏">
            <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
          </svg>
          {{ recipe.title }}
        </h3>
        <p v-if="meta" class="dish-meta">{{ meta }}</p>
        <div v-if="variant === 'list' && recipe.tags.length" class="tag-row">
          <span v-for="item in recipe.tags.slice(0, 3)" :key="item" class="mini-tag">
            #{{ item }}
          </span>
        </div>
      </div>
    </RouterLink>

    <button
      v-if="variant === 'grid'"
      type="button"
      class="quick-cook"
      :class="{ 'is-done': cooking }"
      :disabled="cooking"
      :aria-label="`记录今天${recipe.is_bake ? '烤了' : '做了'}${recipe.title}`"
      @click="emit('cook', props.recipe)"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 13 4 4L19 7" /></svg>
      {{ cooking ? '记录中' : recipe.is_bake ? '烤了' : '做了' }}
    </button>
  </div>
</template>
