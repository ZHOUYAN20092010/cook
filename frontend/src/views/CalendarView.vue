<!-- 美食日历：按月回看做菜记录，支持补记。 -->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { api } from '@/api/client'
import { assetUrl } from '@/utils/base'
import type { CalendarDay, CalendarPayload, Recipe } from '@/types'

interface Cell {
  date: string
  day: number
  info: CalendarDay | undefined
  isToday: boolean
}

const cursor = ref(new Date())
const year = computed(() => cursor.value.getFullYear())
const month = computed(() => cursor.value.getMonth() + 1)
const monthKey = computed(
  () => `${year.value}-${String(month.value).padStart(2, '0')}`,
)
const payload = ref<CalendarPayload | null>(null)
const allRecipes = ref<Recipe[]>([])
const selectedDate = ref('')
const quickRecipeId = ref<number | null>(null)
const quickNote = ref('')
const loading = ref(false)
const error = ref('')

function localDate(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

const today = computed(() => localDate(new Date()))

async function load() {
  loading.value = true
  error.value = ''
  try {
    payload.value = await api.get<CalendarPayload>(
      `/api/calendar?month=${monthKey.value}`,
    )
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

watch(monthKey, load, { immediate: true })

onMounted(async () => {
  try {
    allRecipes.value = await api.get<Recipe[]>('/api/recipes')
  } catch {
    // 补记下拉是增强功能，失败不影响日历本身
  }
})

function shiftMonth(delta: number) {
  cursor.value = new Date(year.value, month.value - 1 + delta, 1)
  selectedDate.value = ''
}

const dayMap = computed(
  () => new Map((payload.value?.days ?? []).map((day) => [day.date, day])),
)

const cells = computed<Cell[]>(() => {
  const firstWeekday = (new Date(year.value, month.value - 1, 1).getDay() + 6) % 7
  const total = new Date(year.value, month.value, 0).getDate()
  const result: Cell[] = []
  for (let i = 0; i < firstWeekday; i++) {
    result.push({ date: '', day: 0, info: undefined, isToday: false })
  }
  for (let day = 1; day <= total; day++) {
    const date = `${monthKey.value}-${String(day).padStart(2, '0')}`
    result.push({
      date,
      day,
      info: dayMap.value.get(date),
      isToday: date === today.value,
    })
  }
  return result
})

const selectedDay = computed(() =>
  selectedDate.value ? dayMap.value.get(selectedDate.value) : undefined,
)

function select(date: string) {
  if (!date) return
  selectedDate.value = selectedDate.value === date ? '' : date
  quickRecipeId.value = null
  quickNote.value = ''
}

async function quickLog() {
  if (!selectedDate.value || !quickRecipeId.value) return
  error.value = ''
  try {
    await api.post(`/api/recipes/${quickRecipeId.value}/cook-logs`, {
      cooked_on: selectedDate.value,
      note: quickNote.value,
    })
    await load()
    quickNote.value = ''
  } catch (err) {
    error.value = err instanceof Error ? err.message : '补记失败'
  }
}

async function removeLog(logId: number) {
  try {
    await api.del(`/api/cook-logs/${logId}`)
    await load()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除失败'
  }
}
</script>

<template>
  <div class="page">
    <section class="calendar-head">
      <div>
        <p class="page-kicker">记录每一餐</p>
        <h1>美食日历</h1>
        <p class="muted">每一道做过的菜，都有一天属于它</p>
      </div>
      <div class="month-nav">
        <button type="button" class="icon-btn" aria-label="上个月" @click="shiftMonth(-1)">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7" /></svg>
        </button>
        <strong>{{ year }} 年 {{ month }} 月</strong>
        <button type="button" class="icon-btn" aria-label="下个月" @click="shiftMonth(1)">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 7 7-7 7" /></svg>
        </button>
      </div>
    </section>

    <p v-if="error" class="flash flash-error">{{ error }}</p>

    <div class="calendar-grid glass-card">
      <span v-for="label in ['一', '二', '三', '四', '五', '六', '日']" :key="label" class="weekday">
        {{ label }}
      </span>
      <button
        v-for="cell in cells"
        :key="cell.date || `blank-${cell.day}`"
        type="button"
        class="day-cell"
        :class="{
          'is-blank': !cell.date,
          'is-today': cell.isToday,
          'has-log': Boolean(cell.info?.count),
          'is-selected': cell.date && cell.date === selectedDate,
        }"
        :disabled="!cell.date"
        @click="select(cell.date)"
      >
        <template v-if="cell.date">
          <span class="day-number">{{ cell.day }}</span>
          <span v-if="cell.info" class="day-dots">
            <i v-for="n in Math.min(cell.info.count, 3)" :key="n"></i>
          </span>
        </template>
      </button>
    </div>

    <div v-if="loading" class="empty">加载中…</div>

    <section v-else-if="selectedDate" class="glass-section day-detail">
      <div class="section-head">
        <h2>{{ selectedDate }} 的美食</h2>
        <span>{{ selectedDay?.count ?? 0 }} 道</span>
      </div>

      <p v-if="!selectedDay" class="muted">这天还没有记录，可以在下面补记。</p>
      <ul v-else class="day-log-list">
        <li v-for="item in selectedDay.items" :key="item.log_id">
          <RouterLink
            :to="item.is_bake ? `/baking/${item.recipe_id}` : `/recipe/${item.recipe_id}`"
            class="day-log-link"
          >
            <img v-if="item.image" :src="assetUrl(item.image)" :alt="item.title" />
            <span v-else class="day-log-placeholder">{{ item.title.slice(0, 1) }}</span>
            <span class="day-log-text">
              <strong>{{ item.title }}</strong>
              <small>{{ item.note || '没有写心得' }}</small>
            </span>
          </RouterLink>
          <button type="button" class="icon-btn" aria-label="删除记录" @click="removeLog(item.log_id)">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
          </button>
        </li>
      </ul>

      <div class="quick-log">
        <select v-model.number="quickRecipeId" aria-label="选择食谱">
          <option :value="null" disabled>选择一道食谱</option>
          <option v-for="item in allRecipes" :key="item.id" :value="item.id">
            {{ item.title }}
          </option>
        </select>
        <input v-model="quickNote" type="text" maxlength="500" placeholder="这次的心得（可留空）" />
        <button type="button" class="btn btn-primary btn-sm" :disabled="!quickRecipeId" @click="quickLog">
          补记
        </button>
      </div>
    </section>

    <div v-else class="calendar-hint muted">点一个日期，查看或补记当天的美食。</div>
  </div>
</template>
