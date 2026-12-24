<!--
  咖啡 / 调酒新建与编辑共用：路由 meta.kind 决定表单字段组。
  - 咖啡：冲煮方式 + 萃取参数（豆子 / 烘焙 / 研磨 / 粉量 / 水量 / 水温 / 时间）；
  - 调酒：调法 + 配方与出品（基酒 / 杯型 / 冰 / 装饰 / 酒精度 / 配方行）；
  - 共用：名称、风味标签、评分、收藏、成品图、步骤、心得。
-->
<script setup lang="ts">
import { computed, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import {
  COCKTAIL_BASES,
  COCKTAIL_GARNISHES,
  COCKTAIL_GLASSES,
  COCKTAIL_ICE,
  COCKTAIL_METHODS,
  COCKTAIL_TAG_SUGGESTIONS,
  COFFEE_GRINDS,
  COFFEE_METHODS,
  COFFEE_ROASTS,
  COFFEE_TAG_SUGGESTIONS,
} from '@/data/drinkOptions'
import { assetUrl } from '@/utils/base'
import type { Drink, DrinkInput, DrinkKind } from '@/types'

const route = useRoute()
const router = useRouter()

// 新建时由路由 meta 决定；编辑时若地址里的模块和实际配方不一致，以返回的 kind 为准
const kind = ref<DrinkKind>(route.meta.kind === 'cocktail' ? 'cocktail' : 'coffee')

function emptyForm(value: DrinkKind): DrinkInput {
  return {
    kind: value,
    title: '',
    method: '',
    beans: '',
    roast: '',
    grind: '',
    dose_g: 0,
    water_g: 0,
    temp_c: 0,
    brew_seconds: 0,
    base: '',
    ingredients: '',
    glass: '',
    ice: '',
    garnish: '',
    abv: 0,
    tags: [],
    rating: 0,
    steps: '',
    note: '',
    image: '',
    favorite: false,
  }
}

const form = reactive<DrinkInput>(emptyForm('coffee'))
const tagsText = ref('')
const coverFile = ref<File | null>(null)
const coverPreview = ref('')
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const copy = computed(() =>
  kind.value === 'coffee'
    ? {
        newTitle: '写一杯咖啡',
        editTitle: '编辑咖啡配方',
        saveBtn: '保存咖啡配方',
        coverHint: '添加成品照片（咖啡 / 杯子）',
        titleLabel: '咖啡名',
        titlePlaceholder: '例如：浅烘耶加雪菲手冲',
        methodLabel: '冲煮方式',
        methodPlaceholder: '例如：手冲 / 意式浓缩 / 冷萃',
        methods: COFFEE_METHODS,
        tagsPlaceholder: '果酸, 花香, 口粮豆',
        tagSuggestions: COFFEE_TAG_SUGGESTIONS,
        ingredientsLabel: '配料（可留空）',
        ingredientsPlaceholder: '牛奶 200ml\n糖浆 10ml',
        stepsLabel: '冲煮步骤（一行一步）',
        stepsPlaceholder: '闷蒸 30 秒\n分两段注水至 225g\n总时长约 2 分 30 秒',
      }
    : {
        newTitle: '记一杯调酒',
        editTitle: '编辑调酒配方',
        saveBtn: '保存调酒配方',
        coverHint: '添加成品照片（酒杯 / 吧台）',
        titleLabel: '酒名',
        titlePlaceholder: '例如：干马天尼 / 莫吉托',
        methodLabel: '调法',
        methodPlaceholder: '例如：摇匀 / 搅拌 / 直调',
        methods: COCKTAIL_METHODS,
        tagsPlaceholder: '清爽, 酸甜, 适合夏天',
        tagSuggestions: COCKTAIL_TAG_SUGGESTIONS,
        ingredientsLabel: '配方（一行一样，名称和用量用空格隔开）',
        ingredientsPlaceholder: '金酒 60ml\n干味美思 10ml\n橄榄 1 颗',
        stepsLabel: '调制步骤（一行一步）',
        stepsPlaceholder: '杯中加满冰，倒入金酒和青柠汁\n搅拌 10 秒\n补苏打水，薄荷叶装饰',
      },
)

function routeId(): string {
  const raw = route.params.id
  return Array.isArray(raw) ? (raw[0] ?? '') : raw
}

function revokePreview() {
  if (coverPreview.value.startsWith('blob:')) URL.revokeObjectURL(coverPreview.value)
}

function resetForm() {
  const value = kind.value
  Object.assign(form, emptyForm(value))
  tagsText.value = ''
  coverFile.value = null
  revokePreview()
  coverPreview.value = ''
  error.value = ''
}

async function load() {
  kind.value = route.meta.kind === 'cocktail' ? 'cocktail' : 'coffee'
  resetForm()
  const id = routeId()
  if (!id) return
  loading.value = true
  try {
    const data = await api.get<Drink>(`/api/drinks/${id}`)
    if (data.kind !== kind.value) {
      kind.value = data.kind
      Object.assign(form, emptyForm(data.kind))
    }
    const base = emptyForm(data.kind)
    for (const key of Object.keys(base) as (keyof DrinkInput)[]) {
      const value = data[key]
      if (value !== undefined && value !== null) {
        // 逐个字段回填，避免把 id / ratio / 时间戳也塞进表单对象
        ;(form as Record<string, unknown>)[key] = value
      }
    }
    tagsText.value = data.tags.join(', ')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

watch(() => route.fullPath, load, { immediate: true })

function pickCover(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  coverFile.value = file
  revokePreview()
  coverPreview.value = URL.createObjectURL(file)
}

onUnmounted(revokePreview)

const tagList = computed(() =>
  tagsText.value
    .split(/[,，]/)
    .map((item) => item.trim())
    .filter(Boolean),
)

function toggleTag(tag: string) {
  const list = [...tagList.value]
  const index = list.indexOf(tag)
  if (index >= 0) list.splice(index, 1)
  else list.push(tag)
  tagsText.value = list.join(', ')
}

function pickMethod(name: string) {
  form.method = form.method === name ? '' : name
}

function setRating(value: number) {
  form.rating = form.rating === value ? 0 : value
}

const ratioPreview = computed(() => {
  const dose = Number(form.dose_g) || 0
  const water = Number(form.water_g) || 0
  if (dose <= 0 || water <= 0) return ''
  const ratio = Math.round((water / dose) * 10) / 10
  return `粉水比约 1:${ratio}`
})

function num(value: unknown): number {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

async function save() {
  if (!form.title.trim()) {
    error.value = `请先填写${copy.value.titleLabel}`
    return
  }
  saving.value = true
  error.value = ''
  const payload: DrinkInput = {
    ...form,
    kind: kind.value,
    title: form.title.trim(),
    method: form.method.trim(),
    beans: form.beans.trim(),
    roast: form.roast.trim(),
    grind: form.grind.trim(),
    base: form.base.trim(),
    ingredients: form.ingredients.trim(),
    glass: form.glass.trim(),
    ice: form.ice.trim(),
    garnish: form.garnish.trim(),
    steps: form.steps.trim(),
    note: form.note.trim(),
    dose_g: num(form.dose_g),
    water_g: num(form.water_g),
    temp_c: num(form.temp_c),
    brew_seconds: num(form.brew_seconds),
    abv: num(form.abv),
    rating: num(form.rating),
    tags: tagList.value,
    favorite: Boolean(form.favorite),
  }
  try {
    const id = routeId()
    let saved = id
      ? await api.put<Drink>(`/api/drinks/${id}`, payload)
      : await api.post<Drink>('/api/drinks', payload)
    if (coverFile.value) {
      const result = await api.uploadImage<{ image: string }>(
        `/api/drinks/${saved.id}/cover`,
        coverFile.value,
      )
      saved = { ...saved, image: result.image }
    }
    const base = saved.kind === 'coffee' ? '/coffee' : '/cocktails'
    await router.push(`${base}/${saved.id}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page page-form drink-form-page" :class="`is-${kind}`">
    <div class="form-topbar">
      <button type="button" class="text-btn" @click="router.back()">取消</button>
      <h1>{{ routeId() ? copy.editTitle : copy.newTitle }}</h1>
      <button type="button" class="text-btn is-strong" :disabled="saving" @click="save">
        {{ saving ? '保存中…' : '保存' }}
      </button>
    </div>

    <p v-if="error" class="flash flash-error">{{ error }}</p>

    <form class="form" @submit.prevent="save">
      <div v-if="loading" class="empty">加载中…</div>
      <template v-else>
        <label class="cover-picker">
          <img v-if="coverPreview || form.image" :src="coverPreview || assetUrl(form.image)" alt="封面预览" />
          <span v-else class="cover-picker-hint">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 7h4l2-3h4l2 3h4v12H4zM12 16a3 3 0 1 0 0-6 3 3 0 0 0 0 6z" />
            </svg>
            {{ copy.coverHint }}
          </span>
          <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" @change="pickCover" />
          <span class="cover-picker-edit">更换</span>
        </label>

        <div class="form-section">
          <h2 class="form-section-title">基本信息</h2>
          <label class="field">
            <span>{{ copy.titleLabel }} <em>*</em></span>
            <input v-model="form.title" type="text" maxlength="100" :placeholder="copy.titlePlaceholder" />
          </label>

          <label class="field">
            <span>{{ copy.methodLabel }}</span>
            <input
              v-model="form.method"
              type="text"
              maxlength="40"
              :placeholder="copy.methodPlaceholder"
              :list="`${kind}-methods`"
            />
          </label>
          <div class="chip-row form-chip-row">
            <button
              v-for="item in copy.methods"
              :key="item"
              type="button"
              class="tag-chip"
              :class="{ 'is-active': form.method === item }"
              @click="pickMethod(item)"
            >
              {{ item }}
            </button>
          </div>

          <label class="field">
            <span>风味标签（用逗号分隔）</span>
            <input v-model="tagsText" type="text" :placeholder="copy.tagsPlaceholder" />
          </label>
          <div class="chip-row form-chip-row">
            <button
              v-for="item in copy.tagSuggestions"
              :key="item"
              type="button"
              class="tag-chip"
              :class="{ 'is-active': tagList.includes(item) }"
              @click="toggleTag(item)"
            >
              #{{ item }}
            </button>
          </div>

          <div class="field">
            <span>评分（再点同一颗可清空）</span>
            <div class="rating-row" role="group" aria-label="评分">
              <button
                v-for="n in 5"
                :key="n"
                type="button"
                class="rating-star"
                :class="{ 'is-on': n <= form.rating }"
                :aria-label="`${n} 星`"
                :aria-pressed="n <= form.rating"
                @click="setRating(n)"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
                </svg>
              </button>
            </div>
          </div>

          <button
            type="button"
            class="favorite-toggle"
            :class="{ 'is-on': form.favorite }"
            @click="form.favorite = !form.favorite"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
            </svg>
            {{ form.favorite ? '已收藏' : '收藏这杯' }}
          </button>
        </div>

        <!-- 咖啡：萃取参数 -->
        <div v-if="kind === 'coffee'" class="form-section">
          <h2 class="form-section-title">萃取参数</h2>
          <label class="field">
            <span>豆子（产地 / 处理法 / 品种）</span>
            <input v-model="form.beans" type="text" maxlength="200" placeholder="例如：埃塞俄比亚 耶加雪菲 水洗" />
          </label>
          <div class="field-row">
            <label class="field">
              <span>烘焙度</span>
              <input v-model="form.roast" type="text" maxlength="20" list="coffee-roasts" placeholder="浅烘 / 中烘 / 深烘" />
            </label>
            <label class="field">
              <span>研磨度</span>
              <input v-model="form.grind" type="text" maxlength="60" list="coffee-grinds" placeholder="中细（手冲）" />
            </label>
          </div>
          <div class="field-row">
            <label class="field">
              <span>粉量（g）</span>
              <input v-model.number="form.dose_g" type="number" min="0" max="5000" step="0.1" inputmode="decimal" />
            </label>
            <label class="field">
              <span>水量 / 液重（g）</span>
              <input v-model.number="form.water_g" type="number" min="0" max="10000" step="0.1" inputmode="decimal" />
            </label>
          </div>
          <p v-if="ratioPreview" class="ratio-preview">{{ ratioPreview }}</p>
          <div class="field-row">
            <label class="field">
              <span>水温（℃）</span>
              <input v-model.number="form.temp_c" type="number" min="0" max="100" step="1" inputmode="numeric" />
            </label>
            <label class="field">
              <span>萃取时间（秒）</span>
              <input v-model.number="form.brew_seconds" type="number" min="0" max="86400" step="1" inputmode="numeric" />
            </label>
          </div>
          <label class="field">
            <span>{{ copy.ingredientsLabel }}</span>
            <textarea v-model="form.ingredients" rows="3" :placeholder="copy.ingredientsPlaceholder"></textarea>
          </label>
        </div>

        <!-- 调酒：配方与出品 -->
        <div v-else class="form-section">
          <h2 class="form-section-title">配方与出品</h2>
          <div class="field-row">
            <label class="field">
              <span>基酒</span>
              <input v-model="form.base" type="text" maxlength="80" list="cocktail-bases" placeholder="金酒 / 威士忌 / 朗姆…" />
            </label>
            <label class="field">
              <span>酒精度（% vol）</span>
              <input v-model.number="form.abv" type="number" min="0" max="100" step="0.1" inputmode="decimal" />
            </label>
          </div>
          <div class="field-row">
            <label class="field">
              <span>杯型</span>
              <input v-model="form.glass" type="text" maxlength="40" list="cocktail-glasses" placeholder="马天尼杯 / 古典杯…" />
            </label>
            <label class="field">
              <span>冰</span>
              <input v-model="form.ice" type="text" maxlength="40" list="cocktail-ice" placeholder="大冰块 / 碎冰 / 无冰" />
            </label>
          </div>
          <label class="field">
            <span>装饰</span>
            <input v-model="form.garnish" type="text" maxlength="80" list="cocktail-garnishes" placeholder="柠檬皮 / 橄榄 / 薄荷叶…" />
          </label>
          <label class="field">
            <span>{{ copy.ingredientsLabel }}</span>
            <textarea v-model="form.ingredients" rows="6" :placeholder="copy.ingredientsPlaceholder"></textarea>
          </label>
        </div>

        <div class="form-section">
          <h2 class="form-section-title">做法与心得</h2>
          <label class="field">
            <span>{{ copy.stepsLabel }}</span>
            <textarea v-model="form.steps" rows="8" :placeholder="copy.stepsPlaceholder"></textarea>
          </label>
          <label class="field">
            <span>备注 / 心得</span>
            <textarea v-model="form.note" rows="3" placeholder="可留空：下次想调整的地方、家人朋友的评价…"></textarea>
          </label>
        </div>

        <button type="submit" class="btn btn-primary form-submit" :disabled="saving">
          {{ saving ? '保存中…' : copy.saveBtn }}
        </button>
      </template>
    </form>

    <!-- 输入建议：只做提示，允许自由填写 -->
    <datalist id="coffee-methods">
      <option v-for="item in COFFEE_METHODS" :key="item" :value="item" />
    </datalist>
    <datalist id="cocktail-methods">
      <option v-for="item in COCKTAIL_METHODS" :key="item" :value="item" />
    </datalist>
    <datalist id="coffee-roasts">
      <option v-for="item in COFFEE_ROASTS" :key="item" :value="item" />
    </datalist>
    <datalist id="coffee-grinds">
      <option v-for="item in COFFEE_GRINDS" :key="item" :value="item" />
    </datalist>
    <datalist id="cocktail-bases">
      <option v-for="item in COCKTAIL_BASES" :key="item" :value="item" />
    </datalist>
    <datalist id="cocktail-glasses">
      <option v-for="item in COCKTAIL_GLASSES" :key="item" :value="item" />
    </datalist>
    <datalist id="cocktail-ice">
      <option v-for="item in COCKTAIL_ICE" :key="item" :value="item" />
    </datalist>
    <datalist id="cocktail-garnishes">
      <option v-for="item in COCKTAIL_GARNISHES" :key="item" :value="item" />
    </datalist>
  </div>
</template>
