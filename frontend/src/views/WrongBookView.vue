<template>
  <div class="page">
    <PageHeader
      title="错题本"
      subtitle="按知识点聚合，错得越多越靠前；重做连对 2 次自动标记「已掌握」，答错后按记忆规律排进今日待复习。"
    />

    <!-- ================= 列表视图 ================= -->
    <template v-if="!detail">
      <!-- 统计区：吴雅晴 StatsCard + WeaknessChart（片段合入，删掉即回滚） -->
      <el-card class="glass-card" shadow="never">
        <div class="stats-grid">
          <StatsCard
            label="错题总数" :value="stats.total" unit="题" tone="primary"
            :hint="`覆盖 ${stats.weakCount} 个知识点`" :loading="loading"
          />
          <StatsCard
            label="未掌握" :value="stats.unmastered" unit="题" tone="danger"
            hint="连对 2 次自动转已掌握" :loading="loading"
          />
          <StatsCard
            label="已掌握" :value="stats.mastered" unit="题" tone="success"
            :hint="`掌握率 ${stats.rate}%`" :loading="loading"
          />
          <StatsCard
            label="今日到期" :value="dueTotal" unit="题" tone="warning"
            hint="按 FSRS 到期时间排队" :loading="loadingDue"
          />
        </div>

        <WeaknessChart
          v-if="!loading"
          :weak-points="weakPoints"
          :max-rows="6"
          class="weak-chart"
        />
      </el-card>

      <!-- 今日待复习队列（K4） -->
      <el-card class="glass-card" shadow="never">
        <div class="queue-head">
          <span class="queue-title">今日待复习</span>
          <el-tag v-if="dueTotal > 0" type="warning" size="small">{{ dueTotal }} 题到期</el-tag>
          <el-button
            v-if="dueTotal > dueItems.length"
            text
            type="primary"
            @click="router.push({ path: '/wrong-book' })"
          >共 {{ dueTotal }} 题</el-button>
        </div>

        <div v-if="loadingDue" class="queue-tip">正在读取到期队列…</div>
        <div v-else-if="dueItems.length === 0" class="queue-tip">
          今天没有到期错题；答错新题后会按记忆规律自动排进来。
        </div>
        <div v-else class="queue-list">
          <button
            v-for="row in dueItems"
            :key="row.wrong_id"
            type="button"
            class="queue-item"
            @click="openDetail(row)"
          >
            <span class="queue-item__name">{{ row.knowledge_name }}</span>
            <span class="queue-item__meta">
              {{ row.state || 'new' }} · 已复习 {{ row.review_count || 0 }} 次
              · {{ dueLabel(row) }}
            </span>
          </button>
        </div>
      </el-card>

      <!-- 筛选器 + 列表 -->
      <el-card class="glass-card" shadow="never">
        <div class="filters">
          <el-select
            v-model="filterKnowledge"
            placeholder="全部知识点"
            clearable
            style="width: 200px;"
            @change="load"
          >
            <el-option
              v-for="w in weakPoints"
              :key="w.knowledge_name"
              :label="`${w.knowledge_name}（错 ${w.wrong_count} 次）`"
              :value="w.knowledge_name"
            />
          </el-select>

          <el-select
            v-model="filterMastered"
            placeholder="全部状态"
            style="width: 140px;"
            @change="load"
          >
            <el-option label="全部状态" value="" />
            <el-option label="未掌握" :value="0" />
            <el-option label="已掌握" :value="1" />
          </el-select>

          <el-button :loading="loading" @click="reloadAll">刷新</el-button>
          <span class="filters__tip">筛选条件走后端（knowledge_name / mastered），分页由后端 limit/offset 控制</span>
        </div>

        <el-table :data="list" v-loading="loading" style="width: 100%;">
          <el-table-column prop="knowledge_name" label="知识点" min-width="160" />
          <el-table-column prop="wrong_count" label="错题次数" width="100" />
          <el-table-column label="连对" width="80">
            <template #default="{ row }">{{ row.correct_streak || 0 }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.mastered ? 'success' : 'info'" size="small">
                {{ row.mastered ? '已掌握' : '未掌握' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="openDetail(row)">查看 / 重做</el-button>
            </template>
          </el-table-column>
        </el-table>

        <EmptyState
          v-if="!loading && list.length === 0"
          state="empty"
          :text="hasFilter ? '当前筛选条件下没有错题，换个条件试试' : '还没有错题，先去做一次智能自测吧'"
        >
          <el-button v-if="hasFilter" @click="clearFilters">清空筛选</el-button>
          <el-button v-else type="primary" @click="router.push('/self-tests')">去自测</el-button>
        </EmptyState>
      </el-card>
    </template>

    <!-- ================= 详情 + 重做 ================= -->
    <el-card v-else class="glass-card" shadow="never">
      <div class="detail-head">
        <el-button size="small" @click="backToList">← 返回列表</el-button>
        <el-tag type="info" size="small">{{ detail.knowledge_name }}</el-tag>
        <el-tag v-if="detail.mastered" type="success" size="small">已掌握</el-tag>
        <el-tag v-if="detail.state" size="small">{{ detail.state }}</el-tag>
      </div>

      <div class="stem">{{ detail.question_stem }}</div>

      <!-- 入口 ③：错题出处，常驻可点（不必先重做） -->
      <el-button
        v-if="detail.evidence_page || detail.evidence_chunk_key"
        link
        type="primary"
        class="evidence-trigger"
        @click="openDetailEvidence"
      >
        出处：{{ locText(detail) }} · 查看原文
      </el-button>

      <!-- 后端返回了选项就做单选；没返回就退化为文本输入 -->
      <el-radio-group
        v-if="hasOptions"
        v-model="retryAnswer"
        class="options"
        :disabled="retrying"
      >
        <el-radio
          v-for="opt in optionsOf(detail)"
          :key="opt.value"
          :label="opt.value"
          :value="opt.value"
          border
        >{{ opt.label }}</el-radio>
      </el-radio-group>
      <el-input
        v-else
        v-model="retryAnswer"
        :disabled="retrying"
        placeholder="输入你的答案（选择题填字母，如 B；判断题填 对 / 错）"
        style="max-width: 420px;"
      />

      <div class="actions">
        <el-button
          type="primary"
          :loading="retrying"
          :disabled="!retryAnswer"
          @click="retry"
        >重做提交</el-button>
      </div>

      <el-alert
        v-if="retryResult"
        :type="retryResult.is_correct ? 'success' : 'error'"
        :closable="false"
        show-icon
        style="margin-top: var(--space-4);"
        :title="retryResult.is_correct
          ? `答对了，当前连对 ${retryResult.correct_streak} 次`
          : '答错了，连对次数已清零'"
      >
        <div style="margin-bottom: var(--space-1);">正确答案：<b>{{ detail.correct_answer }}</b></div>
        <div style="margin-bottom: var(--space-1);">{{ detail.analysis || '（后端未返回解析）' }}</div>
        <div v-if="retryResult.mastered" style="margin-top: var(--space-2); font-weight: 600;">
          连对 2 次，已标记为「已掌握」
        </div>
      </el-alert>
    </el-card>
  </div>
</template>

<script setup>
// B04：PPTX 的出处是幻灯片序号，统一显示「第 N 页」会被当成 PDF 页码，学生找不到位置
function locText(item) {
  if (!item) return '出处见原文'
  if (item.evidence_slide || item.slide_index) {
    return `第 ${item.evidence_slide || item.slide_index} 张幻灯片`
  }
  if (item.evidence_page || item.page_num) {
    return `第 ${item.evidence_page || item.page_num} 页`
  }
  return '出处见原文'
}

import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/utils/http'
import PageHeader from '@/components/PageHeader.vue'
import EmptyState from '@/components/EmptyState.vue'
import StatsCard from '@/components/StatsCard.vue'
import WeaknessChart from '@/components/WeaknessChart.vue'
import { summarizeWrongBook } from '@/utils/wrongStats'
import { openEvidence } from '@/utils/evidenceBus'

function openDetailEvidence() {
  openEvidence({
    chunk_key: detail.value?.evidence_chunk_key || '',
    page_num: detail.value?.evidence_page ?? null
  })
}

const router = useRouter()

const list = ref([])
const weakPoints = ref([])
const loading = ref(false)
const detail = ref(null)
const retryAnswer = ref('')
const retrying = ref(false)
const retryResult = ref(null)

// —— 筛选（后端支持的参数：knowledge_name / mastered） ——
const filterKnowledge = ref('')
const filterMastered = ref('')

// —— 今日待复习队列（K4） ——
const dueItems = ref([])
const dueTotal = ref(0)
const loadingDue = ref(false)

const hasOptions = computed(() =>
  Array.isArray(detail.value?.options) && detail.value.options.length > 0
)

const hasFilter = computed(() => !!filterKnowledge.value || filterMastered.value !== '')

// 统计卡口径：整个错题本（与下方列表同源，筛选时随列表变化）
const stats = computed(() =>
  summarizeWrongBook({ items: list.value, weak_points: weakPoints.value })
)

onMounted(reloadAll)

async function reloadAll() {
  await Promise.all([load(), loadDue()])
}

async function load() {
  loading.value = true
  try {
    // 后端返回 { items, weak_points, total }，不是数组
    const params = {}
    if (filterKnowledge.value) params.knowledge_name = filterKnowledge.value
    if (filterMastered.value !== '' && filterMastered.value !== null) {
      params.mastered = filterMastered.value
    }
    const data = await http.get('/wrong-questions', { params })
    list.value = data?.items || []
    weakPoints.value = data?.weak_points || []
  } catch (e) {
    ElMessage.error('读取错题本失败：' + (e?.message || '网络错误'))
  } finally {
    loading.value = false
  }
}

async function loadDue() {
  loadingDue.value = true
  try {
    // GET /api/wrong-questions/due：只返回已到期项，due_at 升序，空值优先
    const data = await http.get('/wrong-questions/due', { params: { limit: 20 } })
    dueItems.value = (data?.items || []).slice(0, 6)
    dueTotal.value = Number(data?.total || 0)
  } catch (e) {
    // 排期开关关闭（404）时不影响错题本主流程
    dueItems.value = []
    dueTotal.value = 0
  } finally {
    loadingDue.value = false
  }
}

function dueLabel(row) {
  if (!row?.due_at) return '未排期'
  return `到期 ${String(row.due_at).replace('T', ' ').slice(0, 16)}`
}

function clearFilters() {
  filterKnowledge.value = ''
  filterMastered.value = ''
  load()
}

async function openDetail(row) {
  try {
    // 错题详情（含解析与出处）
    detail.value = await http.get(`/wrong-questions/${row.wrong_id}`)
    retryAnswer.value = ''
    retryResult.value = null
  } catch (e) {
    ElMessage.error('读取错题详情失败：' + (e?.message || '网络错误'))
  }
}

function backToList() {
  detail.value = null
  retryAnswer.value = ''
  retryResult.value = null
}

function optionsOf(item) {
  const opts = item.options || []
  return opts.map((text, i) => {
    const s = String(text)
    const m = s.match(/^\s*([A-Da-d])[.、．\s]/)
    const value = m ? m[1].toUpperCase() : String.fromCharCode(65 + i)
    return { value, label: s }
  })
}

async function retry() {
  retrying.value = true
  try {
    // 重做一题：判定对错、更新连对次数、掌握状态与下次到期
    retryResult.value = await http.post(`/wrong-questions/${detail.value.wrong_id}/retry`, {
      answer: retryAnswer.value
    })
    detail.value.correct_streak = retryResult.value.correct_streak
    detail.value.mastered = retryResult.value.mastered
    await reloadAll() // 刷新列表、统计卡与到期队列
  } catch (e) {
    ElMessage.error('重做失败：' + (e?.message || '网络错误'))
  } finally {
    retrying.value = false
  }
}
</script>

<style scoped>
.page {
  max-width: 980px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-5) var(--space-10);
}

/* —— 统计区 —— */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: var(--space-3);
}

.weak-chart {
  margin-top: var(--space-4);
}

/* —— 今日待复习队列 —— */
.queue-head {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}

.queue-title {
  font-weight: 600;
  color: var(--color-text-primary);
}

.queue-tip {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.queue-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--space-2);
}

.queue-item {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-1);
  padding: var(--space-3);
  text-align: left;
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-md);
  background: var(--color-bg-elevated);
  cursor: pointer;
  transition: border-color var(--transition-fast);
}

.queue-item:hover {
  border-color: var(--color-primary-light);
}

.queue-item__name {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
}

.queue-item__meta {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

/* —— 筛选器 —— */
.filters {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex-wrap: wrap;
  margin-bottom: var(--space-4);
}

.filters__tip {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

/* —— 详情 —— */
.detail-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-5);
}

.stem {
  font-size: var(--font-size-md);
  line-height: 1.7;
  margin-bottom: var(--space-5);
  color: var(--color-text-primary);
}

.options {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-2);
}

.options :deep(.el-radio) {
  margin-right: 0;
}

.actions {
  margin-top: var(--space-5);
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
}
</style>
