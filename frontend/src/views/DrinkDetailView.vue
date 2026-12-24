<!--
  咖啡 / 调酒详情：上半屏看参数，下半屏看配方与步骤。
  - 咖啡展示萃取参数（粉量 / 水量 / 粉水比 / 水温 / 时间）；
  - 调酒展示基酒 / 杯型 / 冰 / 装饰 / 酒精度 + 配方清单；
  - 两个模块都有做法清单（可逐项勾选）和心得笔记。
-->
<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { assetUrl } from '@/utils/base'
import type { Drink, DrinkKind } from '@/types'

interface IngredientRow {
  name: string
  amount: string
}

const route = useRoute()
const router = useRouter()

const drink = ref<Drink | null>(null)
const checkedIngredients = ref<number[]>([])
const checkedSteps = ref<number[]>([])
const loading = ref(true)
const error = ref('')
const busy = ref(false)
const toast = ref('')
let toastTimer: ReturnType<typeof setTimeout> | undefined

function routeId(): string {
  const raw = route.params.id
  return Array.isArray(raw) ? (raw[0] ?? '') : raw
}

const kind = computed<DrinkKind>(() =>
  drink.value?.kind ?? (route.meta.kind === 'cocktail' ? 'cocktail' : 'coffee'),
)
const listPath = computed(() => (kind.value === 'coffee' ? '/coffee' : '/cocktails'))
const editPath = computed(() => `${listPath.value}/${routeId()}/edit`)

function lines(text: string): string[] {
  return text
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

/** 把「金酒 45ml」拆成名称 + 用量；没有空格就整行当名称。 */
function parseIngredient(line: string): IngredientRow {
  const index = line.search(/\s/)
  if (index > 0) {
    return { name: line.slice(0, index).trim(), amount: line.slice(index).trim() }
  }
  return { name: line, amount: '' }
}

function formatSeconds(total: number): string {
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  const seconds = total % 60
  return seconds ? `${minutes} 分 ${seconds} 秒` : `${minutes} 分钟`
}

const initial = computed(() =>
  drink.value?.title.trim().slice(0, 1) || (kind.value === 'coffee' ? '咖' : '酒'),
)

const kicker = computed(() => {
  if (!drink.value) return ''
  const prefix = kind.value === 'coffee' ? '咖啡' : '调酒'
  return drink.value.method ? `${prefix} · ${drink.value.method}` : prefix
})

const ingredientRows = computed(() =>
  lines(drink.value?.ingredients ?? '').map(parseIngredient),
)
const steps = computed(() => lines(drink.value?.steps ?? ''))

const specs = computed<{ label: string; value: string }[]>(() => {
  const d = drink.value
  if (!d) return []
  const out: { label: string; value: string }[] = []
  if (d.kind === 'coffee') {
    if (d.beans) out.push({ label: '豆子', value: d.beans })
    if (d.roast) out.push({ label: '烘焙度', value: d.roast })
    if (d.grind) out.push({ label: '研磨度', value: d.grind })
    if (d.dose_g > 0) out.push({ label: '粉量', value: `${d.dose_g} g` })
    if (d.water_g > 0) out.push({ label: '水量 / 液重', value: `${d.water_g} g` })
    if (d.ratio > 0) out.push({ label: '粉水比', value: `1:${d.ratio}` })
    if (d.temp_c > 0) out.push({ label: '水温', value: `${d.temp_c} ℃` })
    if (d.brew_seconds > 0) out.push({ label: '萃取时间', value: formatSeconds(d.brew_seconds) })
  } else {
    if (d.base) out.push({ label: '基酒', value: d.base })
    if (d.glass) out.push({ label: '杯型', value: d.glass })
    if (d.ice) out.push({ label: '冰', value: d.ice })
    if (d.garnish) out.push({ label: '装饰', value: d.garnish })
    if (d.abv > 0) out.push({ label: '酒精度', value: `${d.abv}% vol` })
  }
  return out
})

const copy = computed(() =>
  kind.value === 'coffee'
    ? {
        specTitle: '萃取参数',
        ingredientsTitle: '配料',
        stepsTitle: '冲煮步骤',
        editLabel: '编辑咖啡配方',
        deleteLabel: '删除咖啡配方',
        deleteConfirm: '确定删除这杯咖啡配方吗？',
      }
    : {
        specTitle: '出品参数',
        ingredientsTitle: '配方',
        stepsTitle: '调制步骤',
        editLabel: '编辑调酒配方',
        deleteLabel: '删除调酒配方',
        deleteConfirm: '确定删除这杯调酒配方吗？',
      },
)

async function load() {
  loading.value = true
  error.value = ''
  const id = Number(routeId())
  if (!Number.isFinite(id) || id <= 0) {
    error.value = '无效的配方编号'
    loading.value = false
    return
  }
  try {
    drink.value = await api.get<Drink>(`/api/drinks/${id}`)
    checkedIngredients.value = []
    checkedSteps.value = []
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
    drink.value = null
  } finally {
    loading.value = false
  }
}

watch(() => route.fullPath, load, { immediate: true })

function toggleIngredient(index: number) {
  checkedIngredients.value = checkedIngredients.value.includes(index)
    ? checkedIngredients.value.filter((i) => i !== index)
    : [...checkedIngredients.value, index]
}

function toggleStep(index: number) {
  checkedSteps.value = checkedSteps.value.includes(index)
    ? checkedSteps.value.filter((i) => i !== index)
    : [...checkedSteps.value, index]
}

function showToast(message: string) {
  toast.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = ''
  }, 2200)
}

onUnmounted(() => {
  if (toastTimer) clearTimeout(toastTimer)
})

async function toggleFavorite() {
  if (!drink.value || busy.value) return
  busy.value = true
  try {
    const updated = await api.patch<Drink>(`/api/drinks/${drink.value.id}`, {
      favorite: !drink.value.favorite,
    })
    drink.value = updated
    showToast(updated.favorite ? '已收藏这杯' : '已取消收藏')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '操作失败'
  } finally {
    busy.value = false
  }
}

async function share() {
  if (!drink.value) return
  const url = window.location.href
  const payload = {
    title: drink.value.title,
    text: `${drink.value.title} · 我的食记`,
    url,
  }
  try {
    if (navigator.share) {
      await navigator.share(payload)
      return
    }
    await navigator.clipboard.writeText(url)
    showToast('链接已复制，去分享吧')
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    try {
      await navigator.clipboard.writeText(url)
      showToast('链接已复制')
    } catch {
      showToast('分享失败，请手动复制地址')
    }
  }
}

async function remove() {
  if (!drink.value || !window.confirm(copy.value.deleteConfirm)) return
  try {
    await api.del(`/api/drinks/${drink.value.id}`)
    await router.push(listPath.value)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除失败'
  }
}
</script>

<template>
  <div class="page detail-page drink-page" :class="`is-${kind}`">
    <header class="detail-bar">
      <button type="button" class="round-btn" aria-label="返回" @click="router.back()">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7" /></svg>
      </button>
      <div class="detail-bar-actions">
        <button type="button" class="round-btn" aria-label="分享" @click="share">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 16V4M8 8l4-4 4 4M5 14v5h14v-5" />
          </svg>
        </button>
        <details class="more-menu">
          <summary class="round-btn" aria-label="更多操作">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="5" cy="12" r="1" />
              <circle cx="12" cy="12" r="1" />
              <circle cx="19" cy="12" r="1" />
            </svg>
          </summary>
          <div class="more-pop">
            <RouterLink :to="editPath" class="more-item">{{ copy.editLabel }}</RouterLink>
            <button type="button" class="more-item is-danger" @click="remove">
              {{ copy.deleteLabel }}
            </button>
          </div>
        </details>
      </div>
    </header>

    <p v-if="error" class="flash flash-error">{{ error }}</p>
    <div v-else-if="loading" class="empty">加载中…</div>

    <template v-else-if="drink">
      <section class="detail-intro">
        <p class="page-kicker">{{ kicker }}</p>
        <h1>{{ drink.title }}</h1>
        <div class="stat-row">
          <span v-if="drink.rating" class="stat-pill drink-rating-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
            </svg>
            {{ drink.rating }} / 5 星
          </span>
          <span v-if="drink.kind === 'coffee' && drink.ratio > 0" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 9h2a2.5 2.5 0 0 1 0 5h-2" />
            </svg>
            粉水比 1:{{ drink.ratio }}
          </span>
          <span v-if="drink.kind === 'cocktail' && drink.base" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 4h14l-7 9zM12 13v7M8 20h8M7 7h10" />
            </svg>
            {{ drink.base }}基底
          </span>
          <span v-if="drink.kind === 'cocktail' && drink.abv > 0" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3c2 4 5 6 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2.5-5" />
            </svg>
            约 {{ drink.abv }}% vol
          </span>
          <span v-if="drink.kind === 'coffee' && drink.temp_c > 0" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3c2 4 5 6 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2.5-5" />
            </svg>
            {{ drink.temp_c }} ℃
          </span>
        </div>
      </section>

      <figure class="detail-photo" :class="{ 'is-empty': !drink.image }">
        <img v-if="drink.image" :src="assetUrl(drink.image)" :alt="drink.title" />
        <div v-else class="detail-placeholder">{{ initial }}</div>
      </figure>

      <div class="detail-cta">
        <RouterLink :to="editPath" class="btn btn-primary detail-main-action">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4" />
          </svg>
          {{ copy.editLabel }}
        </RouterLink>
        <button
          type="button"
          class="round-btn round-btn-lg"
          :class="{ 'is-on': drink.favorite }"
          :aria-label="drink.favorite ? '取消收藏' : '收藏'"
          :disabled="busy"
          @click="toggleFavorite"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
          </svg>
        </button>
      </div>

      <div v-if="drink.tags.length" class="tag-row detail-tags">
        <span v-for="item in drink.tags" :key="item" class="tag-chip">#{{ item }}</span>
      </div>

      <section v-if="specs.length" class="panel">
        <div class="panel-head">
          <h2>{{ copy.specTitle }}</h2>
          <span>{{ specs.length }} 项</span>
        </div>
        <dl class="spec-grid">
          <div v-for="item in specs" :key="item.label" class="spec-item">
            <dt>{{ item.label }}</dt>
            <dd>{{ item.value }}</dd>
          </div>
        </dl>
      </section>

      <section v-if="ingredientRows.length" class="panel">
        <div class="panel-head">
          <h2>{{ copy.ingredientsTitle }}</h2>
          <span>{{ checkedIngredients.length }}/{{ ingredientRows.length }}</span>
        </div>
        <ul class="ingredient-list">
          <li
            v-for="(row, index) in ingredientRows"
            :key="`${index}-${row.name}`"
            :class="{ 'is-done': checkedIngredients.includes(index) }"
            @click="toggleIngredient(index)"
          >
            <span class="ingredient-check">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12l4 4 10-10" /></svg>
            </span>
            <span class="ingredient-name">{{ row.name }}</span>
            <span class="ingredient-amount">{{ row.amount }}</span>
          </li>
        </ul>
      </section>

      <section v-if="steps.length" class="panel">
        <div class="panel-head">
          <h2>{{ copy.stepsTitle }}</h2>
          <span>{{ checkedSteps.length }}/{{ steps.length }}</span>
        </div>
        <ol class="step-list">
          <li
            v-for="(item, index) in steps"
            :key="`${index}-${item}`"
            :class="{ 'is-done': checkedSteps.includes(index) }"
            @click="toggleStep(index)"
          >
            <span class="step-no">{{ index + 1 }}</span>
            <p class="step-text">{{ item }}</p>
          </li>
        </ol>
      </section>

      <section v-if="drink.note" class="panel">
        <div class="panel-head"><h2>心得笔记</h2></div>
        <p class="pre-line">{{ drink.note }}</p>
      </section>

      <p class="updated">更新于 {{ drink.updated_at }}</p>
    </template>

    <Transition name="toast">
      <div v-if="toast" class="toast">{{ toast }}</div>
    </Transition>
  </div>
</template>
