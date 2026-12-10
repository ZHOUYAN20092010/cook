<!-- 新建 / 编辑共用：路径带 id 就是编辑，不带就是新建。 -->
<script setup lang="ts">
import { onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { assetUrl } from '@/utils/base'
import type { Recipe, RecipeInput } from '@/types'

const route = useRoute()
const router = useRouter()

const form = reactive<RecipeInput>({
  title: '',
  category: '',
  tags: [],
  servings: 0,
  prep_minutes: 0,
  cook_minutes: 0,
  ingredients: '',
  steps: '',
  note: '',
  image: '',
  favorite: false,
})
const tagsText = ref('')
const coverFile = ref<File | null>(null)
const coverPreview = ref('')
const loading = ref(false)
const saving = ref(false)
const error = ref('')

function routeId(): string {
  const raw = route.params.id
  return Array.isArray(raw) ? (raw[0] ?? '') : raw
}

async function load() {
  error.value = ''
  const id = routeId()
  if (!id) return // /recipe/new：保持空表单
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

watch(() => route.params.id, load, { immediate: true })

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
    error.value = '请先填写菜名'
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
    await router.push(`/recipe/${saved.id}`)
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
      <h1>{{ routeId() ? '编辑食谱' : '写食谱' }}</h1>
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
            添加菜品封面
          </span>
          <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" @change="pickCover" />
          <span class="cover-picker-edit">更换</span>
        </label>

        <div class="form-section">
          <h2 class="form-section-title">基本信息</h2>
          <label class="field">
            <span>菜名 <em>*</em></span>
            <input v-model="form.title" type="text" maxlength="100" placeholder="例如：番茄炒蛋" />
          </label>

          <div class="field-row">
            <label class="field">
              <span>分类</span>
              <input v-model="form.category" type="text" maxlength="40" placeholder="家常菜 / 汤羹 / 甜品" />
            </label>
            <label class="field">
              <span>份数</span>
              <input v-model.number="form.servings" type="number" min="0" max="99" />
            </label>
          </div>

          <label class="field">
            <span>标签（用逗号分隔）</span>
            <input v-model="tagsText" type="text" placeholder="快手菜, 孩子爱吃" />
          </label>

          <div class="field-row">
            <label class="field">
              <span>准备时间（分钟）</span>
              <input v-model.number="form.prep_minutes" type="number" min="0" max="1440" />
            </label>
            <label class="field">
              <span>烹饪时间（分钟）</span>
              <input v-model.number="form.cook_minutes" type="number" min="0" max="1440" />
            </label>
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
            {{ form.favorite ? '已放进贴纸墙' : '收藏到贴纸墙' }}
          </button>
        </div>

        <div class="form-section">
          <h2 class="form-section-title">食材与做法</h2>
          <label class="field">
            <span>食材（一行一样）</span>
            <textarea v-model="form.ingredients" rows="6" placeholder="番茄 2 个&#10;鸡蛋 3 个&#10;盐 少许"></textarea>
          </label>
          <label class="field">
            <span>做法（一行一步）</span>
            <textarea v-model="form.steps" rows="10" placeholder="鸡蛋打散，加少许盐&#10;番茄切块，下锅炒出汁&#10;倒入蛋液，翻炒均匀"></textarea>
          </label>
          <label class="field">
            <span>备注 / 心得</span>
            <textarea v-model="form.note" rows="3" placeholder="可留空"></textarea>
          </label>
        </div>

        <button type="submit" class="btn btn-primary form-submit" :disabled="saving">
          {{ saving ? '保存中…' : '保存食谱' }}
        </button>
      </template>
    </form>
  </div>
</template>
