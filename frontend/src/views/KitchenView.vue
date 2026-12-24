<!--
  能做啥：拿「屯屯鼠」的在库食材，反查食记里的菜。

  这是只读联动：
  - 数据来自屯屯鼠的 /api/items，30~60 秒缓存一次，不碰对方数据库；
  - 连不上就降级（顶部条变灰），食谱本身的增删改查完全不受影响；
  - 常备调料（盐糖油葱姜蒜水）不算缺料，否则每道菜都「缺三样」。

  三段的口径是后端给的，别在这边重算：
  ready  = cookable
  almost = 没写食材之外，缺 ≤2 样
  all    = 写过食材的全部（空菜谱不占地方）
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { pantryApi } from '@/api/pantry'
import { assetUrl } from '@/utils/base'
import type { KitchenItem, KitchenPlan, KitchenRecipe } from '@/types'

type TabKey = 'ready' | 'almost' | 'all'

const tabs: { key: TabKey; label: string }[] = [
  { key: 'ready', label: '材料齐的' },
  { key: 'almost', label: '差一两样' },
  { key: 'all', label: '全部' },
]

const plan = ref<KitchenPlan | null>(null)
const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const tab = ref<TabKey>('ready')

const source = computed(() => plan.value?.source)
const readyList = computed(
  () => plan.value?.recipes.filter((item) => item.cookable) ?? [],
)
const almostList = computed(
  () =>
    plan.value?.recipes.filter(
      (item) => !item.cookable && item.has_ingredients && item.missing.length <= 2,
    ) ?? [],
)
const allList = computed(
  () => plan.value?.recipes.filter((item) => item.has_ingredients) ?? [],
)

/** 当前分段下的列表；分段空了给一句对症的提示，别只甩「暂无数据」 */
const visible = computed<KitchenRecipe[]>(() => {
  if (tab.value === 'ready') return readyList.value
  if (tab.value === 'almost') return almostList.value
  return allList.value
})

const emptyHint = computed(() => {
  if (tab.value === 'ready') return '现在还没有材料全齐的菜，去「差一两样」看看缺什么。'
  if (tab.value === 'almost') return '没有只差一两样的菜，食材备得挺齐。'
  return '还没有写过食材的食谱。'
})

const sourceText = computed(() => {
  const info = source.value
  if (!info) return '正在连接屯屯鼠…'
  if (info.origin === 'tuntunshu') return `已连上屯屯鼠 · ${info.count} 样在库`
  if (info.origin === 'local') return `屯屯鼠未连上，暂用食记本地食材表 · ${info.count} 样`
  return '还没连上屯屯鼠'
})

function briefError(text: string): string {
  // 后端会把每个候选地址的失败拼成「地址 → 异常；地址 → 异常」，
  // 界面上只留最后一个异常类型，够定位就行，别把一地技术细节糊到用户脸上。
  const parts = text.split('；').filter(Boolean)
  const last = parts[parts.length - 1] ?? text
  return last.split('→').pop()?.trim().slice(0, 60) || '连接失败'
}

const sourceHint = computed(() => {
  const info = source.value
  if (!info) return ''
  if (info.ok) {
    return `临期口径：${plan.value?.days ?? 3} 天内到期 · 数据 ${info.fetched_at.replace('T', ' ')} 取自屯屯鼠`
  }
  const reason = briefError(info.error)
  if (info.origin === 'local') return `屯屯鼠连不上（${reason}），暂用本地食材表。`
  return `连不上屯屯鼠（${reason}）。确认屯屯鼠加载项已启动；若换了安装方式仍连不上，把加载项配置里的 pantry_source_url 填成屯屯鼠容器地址（如 http://addon_<仓库ID>_tuntunshu:8100）。`
})

async function load(force = false) {
  if (force) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    plan.value = await pantryApi.kitchen(undefined, 60, force)
    // 第一次进来如果「材料齐的」是空的，自动落到「全部」，避免一眼空白
    if (!readyList.value.length) tab.value = 'all'
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
    plan.value = null
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(() => void load())

function daysLabel(item: KitchenItem): string {
  if (item.days_left === null) return '没记日期'
  if (item.days_left < 0) return `过期 ${-item.days_left} 天`
  if (item.days_left === 0) return '今天到期'
  return `${item.days_left} 天后到期`
}

/**
 * 展示名：优先屯屯鼠里挂的食材（鸡蛋），没有再退回商品名（鲜鸡蛋 500g）。
 * 后端已经把同一食材的多批合成一条，这里跟着用同一个口径，两处不会打架。
 */
function itemLabel(item: KitchenItem): string {
  return item.ingredient || item.name
}

function percent(item: KitchenRecipe): number {
  if (!item.total) return 0
  return Math.round((item.have.length / item.total) * 100)
}

function initial(item: KitchenRecipe): string {
  return item.title.trim().slice(0, 1) || '食'
}
</script>

<template>
  <div class="page kitchen-page">
    <header class="kitchen-head">
      <div>
        <p class="page-kicker">FRIDGE → TABLE</p>
        <h1>能做啥？</h1>
        <p class="muted">按「屯屯鼠」的食材归类算，先吃快过期的</p>
      </div>
      <button
        type="button"
        class="round-btn"
        :class="{ 'is-on': refreshing }"
        aria-label="重新读取库存"
        :disabled="refreshing"
        @click="load(true)"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" />
        </svg>
      </button>
    </header>

    <!-- 数据源状态：连不上不报错，只变灰 + 给一句怎么修 -->
    <div
      class="source-bar"
      :class="{ 'is-off': source && !source.ok, 'is-local': source?.origin === 'local' }"
    >
      <span class="source-dot" aria-hidden="true"></span>
      <div class="source-text">
        <strong>{{ sourceText }}</strong>
        <small>{{ sourceHint }}</small>
      </div>
    </div>

    <!-- 放在状态条下面而不是页尾：浮动 tab 栏会压住页尾那行小字 -->
    <p class="kitchen-foot">
      只读联动：这里不会改动屯屯鼠的库存，做菜也不会自动扣数。
    </p>

    <!-- 没归类的在库商品只能按商品名猜，准确度会打折；提醒一句比默默变差强 -->
    <p v-if="plan?.untagged" class="kitchen-untagged">
      还有 {{ plan.untagged }} 样在库商品没归到食材，只能按商品名对菜谱。
      去「屯屯鼠 → 食材」补一下会更准。
    </p>

    <p v-if="error" class="flash flash-error">{{ error }}</p>

    <div v-if="loading" class="kitchen-grid" aria-label="加载中">
      <div v-for="n in 4" :key="n" class="skeleton-card">
        <div class="skeleton-photo"></div>
        <div class="skeleton-line"></div>
        <div class="skeleton-line short"></div>
      </div>
    </div>

    <template v-else-if="plan">
      <!-- 临期提醒：横滑条，一眼看到该先解决什么 -->
      <section v-if="plan.expiring.length" class="kitchen-expiring">
        <div class="panel-head">
          <h2>先吃掉这些</h2>
          <span>{{ plan.expiring.length }} 样临期</span>
        </div>
        <div class="chip-scroll">
          <span
            v-for="item in plan.expiring"
            :key="`${item.id}-${item.name}`"
            class="expire-chip"
            :title="item.ingredient ? item.name : undefined"
          >
            {{ itemLabel(item) }}
            <b>{{ daysLabel(item) }}</b>
          </span>
        </div>
      </section>

      <!-- 已过期的不参与推荐：只提醒处理，别把「过期」包装成「赶紧做菜」 -->
      <p v-if="plan.expired.length" class="kitchen-expired">
        另有 {{ plan.expired.length }} 样已过期（{{
          plan.expired
            .slice(0, 4)
            .map((item) => itemLabel(item))
            .join('、')
        }}{{ plan.expired.length > 4 ? '…' : '' }}），建议检查后处理，不计入推荐。
      </p>

      <div class="kitchen-stats">
        <span><strong>{{ plan.summary.cookable }}</strong> 道现在能做</span>
        <span><strong>{{ plan.summary.almost }}</strong> 道差一点</span>
        <span><strong>{{ plan.summary.expiring_items }}</strong> 样临期</span>
      </div>

      <div class="segmented" role="tablist" aria-label="能做程度">
        <button
          v-for="item in tabs"
          :key="item.key"
          type="button"
          role="tab"
          class="segment"
          :class="{ 'is-active': tab === item.key }"
          :aria-selected="tab === item.key"
          @click="tab = item.key"
        >
          {{ item.label }}
          <span class="chip-num">
            {{
              item.key === 'ready'
                ? readyList.length
                : item.key === 'almost'
                  ? almostList.length
                  : allList.length
            }}
          </span>
        </button>
      </div>

      <p v-if="!visible.length" class="muted kitchen-empty">{{ emptyHint }}</p>

      <div v-else class="kitchen-grid">
        <RouterLink
          v-for="item in visible"
          :key="item.recipe_id"
          :to="item.is_bake ? `/baking/${item.recipe_id}` : `/recipe/${item.recipe_id}`"
          class="kitchen-card"
          :class="{ 'is-ready': item.cookable }"
        >
          <div class="kitchen-thumb">
            <img
              v-if="item.image"
              :src="assetUrl(item.image)"
              :alt="item.title"
              loading="lazy"
            />
            <span v-else>{{ initial(item) }}</span>
          </div>

          <div class="kitchen-body">
            <h3>
              {{ item.title }}
              <span v-if="item.is_bake" class="bake-tag">烘焙</span>
              <span v-if="item.cookable" class="ready-badge">材料齐</span>
            </h3>
            <p class="kitchen-meta">
              {{ item.have.length }}/{{ item.total }} 样在库 ·
              {{ item.missing.length ? `还差 ${item.missing.length} 样` : '不用补料' }}
            </p>
            <div class="kitchen-bar" aria-hidden="true">
              <i :style="{ width: `${percent(item)}%` }"></i>
            </div>
            <div class="tag-row kitchen-tags">
              <span
                v-for="name in item.expiring.slice(0, 3)"
                :key="`e-${name}`"
                class="mini-tag is-expiring"
              >
                用掉 {{ name }}
              </span>
              <span
                v-for="name in item.expired_used.slice(0, 2)"
                :key="`x-${name}`"
                class="mini-tag is-warn"
                :title="`${name} 已过期，用之前先确认还能不能吃`"
              >
                含过期 {{ name }}
              </span>
              <span
                v-for="line in item.missing.slice(0, 3)"
                :key="`m-${line}`"
                class="mini-tag is-missing"
              >
                缺 {{ line }}
              </span>
              <span v-if="item.missing.length > 3" class="mini-tag">
                +{{ item.missing.length - 3 }}
              </span>
            </div>
          </div>
        </RouterLink>
      </div>
    </template>
  </div>
</template>
