<!-- 详情页：Foodii 式标题 + 贴纸大图 + 用量右对齐食材 + 蓝色序号步骤。 -->
<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { pantryApi } from '@/api/pantry'
import { assetUrl } from '@/utils/base'
import type { CookLog, KitchenRecipePayload, Recipe } from '@/types'

interface IngredientRow {
  name: string
  amount: string
}

const route = useRoute()
const router = useRouter()

const recipe = ref<Recipe | null>(null)
const logs = ref<CookLog[]>([])
/**
 * 备料情况：来自「屯屯鼠」联动，纯锦上添花。
 * 拿不到（对方没启动 / 没配地址）就当没有这一栏，绝不影响食谱本身的展示。
 */
const kitchen = ref<KitchenRecipePayload | null>(null)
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

function localDate(date: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function lines(text: string): string[] {
  return text
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

/** 把「番茄 2 个」拆成名称 + 用量；没有空格就整行当名称。 */
function parseIngredient(line: string): IngredientRow {
  const index = line.search(/\s/)
  if (index > 0) {
    return { name: line.slice(0, index).trim(), amount: line.slice(index).trim() }
  }
  return { name: line, amount: '' }
}

function formatDate(value: string): string {
  const [, month, day] = value.split('-')
  return `${Number(month)} 月 ${Number(day)} 日`
}

const ingredients = computed(() => lines(recipe.value?.ingredients ?? ''))
const ingredientRows = computed(() => ingredients.value.map(parseIngredient))
const steps = computed(() => lines(recipe.value?.steps ?? ''))
const initial = computed(() => recipe.value?.title.trim().slice(0, 1) || '食')
const bake = computed(() => recipe.value?.is_bake === true)
/** 烘焙和食谱是两个入口：编辑 / 删除后回到对应列表，链接也走对应路径 */
const basePath = computed(() => (bake.value ? '/baking' : '/recipe'))
const totalTime = computed(() => {
  const item = recipe.value
  if (!item) return 0
  return item.prep_minutes + (item.is_bake ? item.bake_minutes : item.cook_minutes)
})
const hasBakeSpec = computed(() => {
  const item = recipe.value
  if (!item || !item.is_bake) return false
  return Boolean(item.bake_tin || item.bake_temp_c || item.bake_minutes || item.prep_minutes)
})

async function loadKitchen(id: number) {
  try {
    kitchen.value = await pantryApi.kitchenRecipe(id)
  } catch {
    // 联动失败是正常降级：没这一栏，不是错误
    kitchen.value = null
  }
}

async function load() {
  loading.value = true
  error.value = ''
  const id = Number(routeId())
  if (!Number.isFinite(id) || id <= 0) {
    error.value = '无效的食谱编号'
    loading.value = false
    return
  }
  try {
    const [detail, history] = await Promise.all([
      api.get<Recipe>(`/api/recipes/${id}`),
      api.get<CookLog[]>(`/api/recipes/${id}/cook-logs`),
    ])
    recipe.value = detail
    logs.value = history
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
    recipe.value = null
  } finally {
    loading.value = false
  }
  // 不 await：备料栏自己慢慢来，别拖住正文
  void loadKitchen(id)
}

// 编辑页保存后回到这里，参数变化要重新拉数据
watch(() => route.params.id, load, { immediate: true })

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

async function cookToday() {
  if (!recipe.value || busy.value) return
  busy.value = true
  try {
    await api.post(`/api/recipes/${recipe.value.id}/cook-logs`, {
      cooked_on: localDate(),
      note: '',
    })
    await load()
    showToast(bake.value ? '已记下这次烘焙' : '已记下今天这一餐')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '打卡失败'
  } finally {
    busy.value = false
  }
}

async function toggleFavorite() {
  if (!recipe.value || busy.value) return
  busy.value = true
  try {
    const updated = await api.patch<Recipe>(`/api/recipes/${recipe.value.id}`, {
      favorite: !recipe.value.favorite,
    })
    recipe.value = updated
    showToast(updated.favorite ? '已收藏到贴纸墙' : '已取消收藏')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '操作失败'
  } finally {
    busy.value = false
  }
}

async function share() {
  if (!recipe.value) return
  const url = window.location.href
  const payload = {
    title: recipe.value.title,
    text: `${recipe.value.title} · 我的食记`,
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

async function removeLog(logId: number) {
  try {
    await api.del(`/api/cook-logs/${logId}`)
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除记录失败'
  }
}

async function remove() {
  if (!recipe.value || !window.confirm(`确定删除「${recipe.value.title}」吗？`)) return
  try {
    await api.del(`/api/recipes/${recipe.value.id}`)
    await router.push(bake.value ? '/baking' : '/')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除失败'
  }
}
</script>

<template>
  <div class="page detail-page">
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
            <RouterLink :to="`${basePath}/${routeId()}/edit`" class="more-item">
              {{ bake ? '编辑烘焙方子' : '编辑食谱' }}
            </RouterLink>
            <button type="button" class="more-item is-danger" @click="remove">
              {{ bake ? '删除烘焙方子' : '删除食谱' }}
            </button>
          </div>
        </details>
      </div>
    </header>

    <p v-if="error" class="flash flash-error">{{ error }}</p>
    <div v-else-if="loading" class="empty">加载中…</div>

    <template v-else-if="recipe">
      <section class="detail-intro">
        <p class="page-kicker">{{ recipe.category || (bake ? 'BAKING' : 'RECIPE') }}</p>
        <h1>{{ recipe.title }}</h1>
        <div class="stat-row">
          <span v-if="recipe.servings" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="9" cy="8" r="3" />
              <path d="M3.5 20c.5-4 2.5-6 5.5-6s5 2 5.5 6M16 5a3 3 0 0 1 0 6M17 14c2.3.4 3.6 2.2 4 5" />
            </svg>
            {{ recipe.servings }} {{ bake ? '份' : '人份' }}
          </span>
          <span v-if="totalTime" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="8" />
              <path d="M12 8v4l3 2" />
            </svg>
            {{ totalTime }} 分钟
          </span>
          <span v-if="bake && recipe.bake_temp_c" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3c2 4 5 6 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2.5-5" />
            </svg>
            {{ recipe.bake_temp_c }} ℃
          </span>
          <span v-if="recipe.cook_count" class="stat-pill">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3c2 4 5 6 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2.5-5" />
            </svg>
            做过 {{ recipe.cook_count }} 次
          </span>
        </div>
      </section>

      <figure class="detail-photo" :class="{ 'is-empty': !recipe.image }">
        <img v-if="recipe.image" :src="assetUrl(recipe.image)" :alt="recipe.title" />
        <div v-else class="detail-placeholder">{{ initial }}</div>
      </figure>

      <div class="detail-cta">
        <button
          type="button"
          class="btn btn-primary detail-main-action"
          :disabled="busy"
          @click="cookToday"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12l4 4 10-10" /></svg>
          {{ bake ? '今天烤了' : '今天做了' }}
        </button>
        <button
          type="button"
          class="round-btn round-btn-lg"
          :class="{ 'is-on': recipe.favorite }"
          :aria-label="recipe.favorite ? '取消收藏' : '收藏'"
          :disabled="busy"
          @click="toggleFavorite"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
          </svg>
        </button>
      </div>

      <div v-if="recipe.tags.length" class="tag-row detail-tags">
        <span v-for="item in recipe.tags" :key="item" class="tag-chip">#{{ item }}</span>
      </div>

      <!-- 烘焙专属参数：模具、上下火温度和烘烤时间，一眼能看到 -->
      <section v-if="bake && hasBakeSpec" class="panel">
        <div class="panel-head"><h2>烘烤参数</h2></div>
        <dl class="spec-grid">
          <div v-if="recipe.bake_tin" class="spec-item">
            <dt>模具 / 尺寸</dt>
            <dd>{{ recipe.bake_tin }}</dd>
          </div>
          <div v-if="recipe.bake_temp_c" class="spec-item">
            <dt>上下火温度</dt>
            <dd>{{ recipe.bake_temp_c }} ℃</dd>
          </div>
          <div v-if="recipe.bake_minutes" class="spec-item">
            <dt>烘烤时间</dt>
            <dd>{{ recipe.bake_minutes }} 分钟</dd>
          </div>
          <div v-if="recipe.prep_minutes" class="spec-item">
            <dt>准备时间</dt>
            <dd>{{ recipe.prep_minutes }} 分钟</dd>
          </div>
        </dl>
      </section>

      <!-- 备料：能做的第一判断，放在食材清单前面 -->
      <section v-if="kitchen && kitchen.recipe.has_ingredients" class="panel kitchen-panel">
        <div class="panel-head">
          <h2>备料</h2>
          <span :class="kitchen.recipe.cookable ? 'is-ready' : 'is-short'">
            {{
              kitchen.recipe.cookable
                ? '材料齐了'
                : `还差 ${kitchen.recipe.missing.length} 样`
            }}
          </span>
        </div>
        <p v-if="!kitchen.source.ok" class="muted kitchen-note">
          屯屯鼠没连上，这一栏按食记本地食材估算，仅供参考。
        </p>
        <div v-if="kitchen.recipe.expiring.length" class="tag-row">
          <span
            v-for="name in kitchen.recipe.expiring"
            :key="`x-${name}`"
            class="mini-tag is-expiring"
          >
            用掉临期的 {{ name }}
          </span>
        </div>
        <div v-if="kitchen.recipe.expired_used.length" class="tag-row">
          <span
            v-for="name in kitchen.recipe.expired_used"
            :key="`xp-${name}`"
            class="mini-tag is-warn"
          >
            含过期 {{ name }}，下锅前先确认
          </span>
        </div>
        <div v-if="kitchen.recipe.missing.length" class="tag-row">
          <span
            v-for="line in kitchen.recipe.missing"
            :key="`m-${line}`"
            class="mini-tag is-missing"
          >
            缺 {{ line }}
          </span>
        </div>
        <p v-if="kitchen.recipe.staples.length" class="muted kitchen-note">
          常备不用买：{{ kitchen.recipe.staples.join('、') }}
        </p>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>{{ bake ? '材料' : '食材' }}</h2>
          <span>{{ checkedIngredients.length }}/{{ ingredientRows.length }}</span>
        </div>
        <ul v-if="ingredientRows.length" class="ingredient-list">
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
        <p v-else class="muted">{{ bake ? '还没写材料' : '还没写食材' }}</p>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>{{ bake ? '步骤' : '做法' }}</h2>
          <span>{{ checkedSteps.length }}/{{ steps.length }}</span>
        </div>
        <ol v-if="steps.length" class="step-list">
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
        <p v-else class="muted">{{ bake ? '还没写步骤' : '还没写做法' }}</p>
      </section>

      <section v-if="recipe.note" class="panel">
        <div class="panel-head"><h2>心得笔记</h2></div>
        <p class="pre-line">{{ recipe.note }}</p>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>{{ bake ? '烘烤记录' : '做菜记录' }}</h2>
          <span>{{ logs.length }} 次</span>
        </div>
        <p v-if="!logs.length" class="muted">
          点上面的「{{ bake ? '今天烤了' : '今天做了' }}」，记下第一次。
        </p>
        <ul v-else class="log-list">
          <li v-for="log in logs" :key="log.id">
            <span class="log-dot"></span>
            <span class="log-date">{{ formatDate(log.cooked_on) }}</span>
            <span class="log-note">{{ log.note || '今天也好好吃饭了' }}</span>
            <button
              type="button"
              class="icon-btn"
              aria-label="删除记录"
              @click="removeLog(log.id)"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
            </button>
          </li>
        </ul>
      </section>

      <p class="updated">更新于 {{ recipe.updated_at }}</p>
    </template>

    <Transition name="toast">
      <div v-if="toast" class="toast">{{ toast }}</div>
    </Transition>
  </div>
</template>
