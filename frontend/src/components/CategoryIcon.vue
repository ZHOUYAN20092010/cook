<!-- 分类小图标：按关键词挑一个线性图标，避免不同分类都长一样。 -->
<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ name: string }>()

const ICONS: Record<string, string> = {
  all: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  pan: 'M4 11h13a3 3 0 0 1 0 6H7a3 3 0 0 1-3-3zM17 12h3M8 7c0-1 .8-1.4.8-2.4M12 7c0-1 .8-1.4.8-2.4',
  bolt: 'M13 2 5 14h6l-1 8 8-12h-6z',
  cake: 'M5 20h14M6 20v-6h12v6M8 14v-4h8v4M12 3v3M9 6h6',
  bowl: 'M4 11h16a8 8 0 0 1-16 0zM8 7c0-1 .8-1.4.8-2.4M12 7c0-1 .8-1.4.8-2.4M16 7c0-1 .8-1.4.8-2.4',
  cup: 'M6 7h12l-1 13H7zM9 3v2M15 3v2M10 11h4',
  coffee: 'M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 9h2a2.5 2.5 0 0 1 0 5h-2M8 3v2M12 3v2',
  cocktail: 'M5 4h14l-7 9zM12 13v7M8 20h8M7 7h10',
  leaf: 'M5 19C5 10 12 5 20 5c0 8-5 15-15 14zM5 19c3-5 6-7 10-9',
  fish: 'M4 12c4-5 10-5 14 0-4 5-10 5-14 0zM18 12l2-3v6zM8 12h.01',
  utensils: 'M7 3v7a2 2 0 0 0 4 0V3M9 3v18M17 3c-2 2-2 5 0 7v11',
}

function pick(name: string): string {
  if (!name || name === 'all' || name === '全部') return 'all'
  if (/甜|烘焙|蛋糕|面包/.test(name)) return 'cake'
  if (/汤|粥|羹|锅/.test(name)) return 'bowl'
  if (/咖啡/.test(name)) return 'coffee'
  if (/调酒|鸡尾酒|酒/.test(name)) return 'cocktail'
  if (/饮|茶|果汁/.test(name)) return 'cup'
  if (/素|沙拉|蔬|轻食/.test(name)) return 'leaf'
  if (/海鲜|鱼|虾|蟹/.test(name)) return 'fish'
  if (/快手|凉|小菜|早餐/.test(name)) return 'bolt'
  if (/家常|炒|肉|菜/.test(name)) return 'pan'
  return 'utensils'
}

const icon = computed(() => ICONS[pick(props.name)] ?? ICONS.utensils)
</script>

<template>
  <svg class="cat-icon" viewBox="0 0 24 24" aria-hidden="true">
    <path :d="icon" />
  </svg>
</template>
