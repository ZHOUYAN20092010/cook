<!-- 新建 / 编辑共用：路径带 id 就是编辑，不带就是新建。 -->
<script setup lang="ts">
import { computed, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { assetUrl } from '@/utils/base'
import type { Recipe, RecipeInput } from '@/types'

const route = useRoute()
const router = useRouter()

/** 空表单；烘焙入口（meta.bake）默认打上 is_bake 并预填分类「烘焙」 */
function emptyForm(bake: boolean): RecipeInput {
  return {
    title: '',
    category: bake ? '烘焙' : '',
    tags: [],
    servings: 0,
    prep_minutes: 0,
    cook_minutes: 0,
    ingredients: '',
    steps: '',
    note: '',
    image: '',
    favorite: false,
    is_bake: bake,
    bake_tin: '',
    bake_temp_c: 0,
    bake_minutes: 0,
  }
}

const form = reactive<RecipeInput>(emptyForm(route.meta.bake === true))
/** 模板按 form.is_bake 切字段组，所以从 /recipe/:id/edit 打开烘焙方子也会自动切到烘焙表单 */
const bakeMode = computed(() => form.is_bake)
const tagsText = ref('')
const coverFile = ref<File | null>(null)
const coverPreview = ref('')
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const tinSuggestions = ['6 寸圆模', '8 寸圆模', '28cm 方烤盘', '12 连玛芬模']
const tempSuggestions = [150, 160, 170, 180]

const copy = computed(() =>
  bakeMode.value
    ? {
        ingredientPlaceholder:
          '低筋面粉 70g\n鸡蛋 4 个\n细砂糖 60g\n牛奶 50g\n玉米油 40g',
        stepPlaceholder:
          '蛋白蛋黄分离，蛋白分三次加糖打至硬性发泡\n蛋黄糊翻拌均匀\n150℃ 烤 50 分钟，出炉倒扣放凉',
      }
    : {
        ingredientPlaceholder: '番茄 2 个\n鸡蛋 3 个\n盐 少许',
        stepPlaceholder: '鸡蛋打散，加少许盐\n番茄切块，下锅炒出汁\n倒入蛋液，翻炒均匀',
      },
)

function pickTin(value: string) {
  form.bake_tin = form.bake_tin === value ? '' : value
}

function pickTemp(value: number) {
  form.bake_temp_c = form.bake_temp_c === value ? 0 : value
}

function routeId(): string {
  const raw = route.params.id
  return Array.isArray(raw) ? (raw[0] ?? '') : raw
}

async function load() {
  error.value = ''
  const id = routeId()
  if (!id) {
    // /recipe/new 或 /baking/new：按入口重置成空表单（两个入口共用组件，切路由时实例会复用）
    Object.assign(form, emptyForm(route.meta.bake === true))
    tagsText.value = ''
    return
  }
  loading.value = true
  try {
    const data = await api.get<Recipe>(`/api/recipes/${id}`)
    Object.assign(form, data)
    tagsText.value = data.tags.join(', ')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

watch(() => [route.params.id, route.meta.bake] as const, load, { immediate: true })

function pickCover(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  coverFile.value = file
  if (coverPreview.value.startsWith('blob:')) URL.revokeObjectURL(coverPreview.value)
  coverPreview.value = URL.createObjectURL(file)
}

onUnmounted(() => {
  if (coverPreview.value.startsWith('blob:')) URL.revokeObjectURL(coverPreview.value)
})

async function save() {
  if (!form.title.trim()) {
    error.value = bakeMode.value ? '请先填写点心名' : '请先填写菜名'
    return
  }
  saving.value = true
  error.value = ''
  const payload: RecipeInput = {
    ...form,
    title: form.title.trim(),
    category: form.category.trim(),
    tags: tagsText.value
      .split(/[,，]/)
      .map((item) => item.trim())
      .filter(Boolean),
  }
  try {
    const id = routeId()
    let saved = id
      ? await api.put<Recipe>(`/api/recipes/${id}`, payload)
      : await api.post<Recipe>('/api/recipes', payload)
    if (coverFile.value) {
      const result = await api.uploadImage<{ image: string }>(
        `/api/recipes/${saved.id}/cover`,
        coverFile.value,
      )
      saved = { ...saved, image: result.image }
    }
    await router.push(`${saved.is_bake ? '/baking' : '/recipe'}/${saved.id}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page page-form">
    <div class="form-topbar">
      <button type="button" class="text-btn" @click="router.back()">取消</button>
      <h1>{{ routeId() ? '编辑' : '写' }}{{ bakeMode ? '烘焙方子' : '食谱' }}</h1>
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
            {{ bakeMode ? '添加成品图' : '添加菜品封面' }}
          </span>
          <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" @change="pickCover" />
          <span class="cover-picker-edit">更换</span>
        </label>

        <div class="form-section">
          <h2 class="form-section-title">基本信息</h2>
          <label class="field">
            <span>{{ bakeMode ? '点心名' : '菜名' }} <em>*</em></span>
            <input
              v-model="form.title"
              type="text"
              maxlength="100"
              :placeholder="bakeMode ? '例如：戚风蛋糕' : '例如：番茄炒蛋'"
            />
          </label>

          <div class="field-row">
            <label class="field">
              <span>分类</span>
              <input
                v-model="form.category"
                type="text"
                maxlength="40"
                :placeholder="bakeMode ? '烘焙 / 蛋糕 / 面包' : '家常菜 / 汤羹 / 甜品'"
              />
            </label>
            <label class="field">
              <span>份数</span>
              <input v-model.number="form.servings" type="number" min="0" max="99" />
            </label>
          </div>

          <label class="field">
            <span>标签（用逗号分隔）</span>
            <input
              v-model="tagsText"
              type="text"
              :placeholder="bakeMode ? '下午茶, 生日, 低糖' : '快手菜, 孩子爱吃'"
            />
          </label>

          <div v-if="!bakeMode" class="field-row">
            <label class="field">
              <span>准备时间（分钟）</span>
              <input v-model.number="form.prep_minutes" type="number" min="0" max="1440" />
            </label>
            <label class="field">
              <span>烹饪时间（分钟）</span>
              <input v-model.number="form.cook_minutes" type="number" min="0" max="1440" />
            </label>
          </div>
          <label v-else class="field">
            <span>准备时间（分钟）</span>
            <input v-model.number="form.prep_minutes" type="number" min="0" max="1440" />
          </label>

          <button
            type="button"
            class="favorite-toggle"
            :class="{ 'is-on': form.favorite }"
            @click="form.favorite = !form.favorite"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3.5l2.4 5 5.6.8-4 4 .9 5.7-4.9-2.7-4.9 2.7.9-5.7-4-4 5.6-.8z" />
            </svg>
            {{ form.favorite ? '已放进贴纸墙' : '收藏到贴纸墙' }}
          </button>
        </div>

        <div v-if="bakeMode" class="form-section">
          <h2 class="form-section-title">烘烤参数</h2>
          <label class="field">
            <span>模具 / 尺寸</span>
            <input
              v-model="form.bake_tin"
              type="text"
              maxlength="60"
              placeholder="例如：6 寸圆模"
            />
          </label>
          <div class="chip-row form-chip-row">
            <button
              v-for="item in tinSuggestions"
              :key="item"
              type="button"
              class="tag-chip"
              :class="{ 'is-active': form.bake_tin === item }"
              @click="pickTin(item)"
            >
              {{ item }}
            </button>
          </div>

          <div class="field-row">
            <label class="field">
              <span>上下火温度（℃）</span>
              <input
                v-model.number="form.bake_temp_c"
                type="number"
                min="0"
                max="500"
                inputmode="numeric"
                placeholder="160"
              />
            </label>
            <label class="field">
              <span>烘烤时间（分钟）</span>
              <input
                v-model.number="form.bake_minutes"
                type="number"
                min="0"
                max="1440"
                inputmode="numeric"
                placeholder="40"
              />
            </label>
          </div>
          <div class="chip-row form-chip-row">
            <button
              v-for="item in tempSuggestions"
              :key="item"
              type="button"
              class="tag-chip"
              :class="{ 'is-active': form.bake_temp_c === item }"
              @click="pickTemp(item)"
            >
              {{ item }}℃
            </button>
          </div>
        </div>

        <div class="form-section">
          <h2 class="form-section-title">{{ bakeMode ? '材料与步骤' : '食材与做法' }}</h2>
          <label class="field">
            <span>{{ bakeMode ? '材料' : '食材' }}（一行一样）</span>
            <textarea
              v-model="form.ingredients"
              rows="6"
              :placeholder="copy.ingredientPlaceholder"
            ></textarea>
          </label>
          <label class="field">
            <span>{{ bakeMode ? '步骤' : '做法' }}（一行一步）</span>
            <textarea
              v-model="form.steps"
              rows="10"
              :placeholder="copy.stepPlaceholder"
            ></textarea>
          </label>
          <label class="field">
            <span>备注 / 心得</span>
            <textarea v-model="form.note" rows="3" placeholder="可留空"></textarea>
          </label>
        </div>

        <button type="submit" class="btn btn-primary form-submit" :disabled="saving">
          {{ saving ? '保存中…' : bakeMode ? '保存烘焙方子' : '保存食谱' }}
        </button>
      </template>
    </form>
  </div>
</template>
