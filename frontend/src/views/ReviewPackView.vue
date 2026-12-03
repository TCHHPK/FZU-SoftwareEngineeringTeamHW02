<template>
  <div class="page">
    <PageHeader
      title="复习包与冲刺计划"
      subtitle="一份课件聚合成笔记 / 考点 / 导图 / 自测卷 / 错题五章，可整包导出 Word；再按考试日期倒排每天复习什么。"
    />

    <!-- 任务选择：两个功能共用 -->
    <el-card class="glass-card" shadow="never">
      <el-form label-width="90px">
        <el-form-item label="整理任务">
          <el-select
            v-model="sessionId"
            placeholder="选择一个已完成的任务"
            style="width: 100%;"
            :loading="loadingSessions"
          >
            <el-option
              v-for="s in sessions"
              :key="s.session_id"
              :label="`#${s.session_id} ${s.course_name || '未命名课程'}（${s.source_file || ''}）`"
              :value="s.session_id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <EmptyState
        v-if="!loadingSessions && sessions.length === 0"
        state="empty"
        text="还没有已完成的整理任务：先上传课件并整理一份，再来生成复习包"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>
    </el-card>

    <el-tabs v-model="activeTab" class="tabs">
      <!-- ================= K1 复习包 ================= -->
      <el-tab-pane label="复习包" name="pack">
        <el-card class="glass-card" shadow="never">
          <div class="toolbar">
            <el-button type="primary" :loading="creatingPack" @click="createPack">
              生成复习包
            </el-button>
            <el-button
              v-if="packId"
              type="success"
              :loading="exporting"
              @click="exportPack"
            >导出 Word</el-button>
            <span v-if="generatedAt" class="toolbar__meta">生成于 {{ generatedAt }}</span>
          </div>

          <EmptyState
            v-if="packState === 'loading'"
            state="loading"
            text="正在聚合五章内容…"
          />
          <EmptyState
            v-else-if="packState === 'error'"
            state="error"
            :text="packError"
          >
            <el-button @click="createPack">重试</el-button>
          </EmptyState>
          <EmptyState
            v-else-if="!packId"
            state="empty"
            text="选好任务后点「生成复习包」，十秒左右就能拿到五章与导出文件"
          />

          <template v-else>
            <div class="chapter-grid">
              <div
                v-for="ch in chapters"
                :key="ch.key"
                class="chapter"
                :class="{ 'is-empty': ch.empty }"
              >
                <div class="chapter__head">
                  <span class="chapter__title">{{ ch.title || chapterTitle(ch.key) }}</span>
                  <el-tag
                    size="small"
                    :type="ch.empty ? 'info' : 'success'"
                  >{{ ch.empty ? '空章' : `${ch.item_count} 项` }}</el-tag>
                </div>
                <p class="chapter__body">
                  {{ ch.empty ? '本次未生成此项' : `已聚合 ${ch.item_count} 项，导出 Word 后可见完整内容` }}
                </p>
              </div>
            </div>

            <el-alert
              type="info"
              :closable="false"
              show-icon
              style="margin-top: var(--space-4);"
              title="预览口径"
              description="契约 3.1 只返回五章的元信息（标题 / 条目数 / 是否空章），完整正文在导出的 Word 里；空章按约定写「本次未生成此项」，导出不会为凑章临时生成导图。"
            />
          </template>
        </el-card>
      </el-tab-pane>

      <!-- ================= K2 考前冲刺计划 ================= -->
      <el-tab-pane label="冲刺计划" name="plan">
        <el-card class="glass-card" shadow="never">
          <el-form label-width="90px" class="plan-form">
            <el-form-item label="考试日期">
              <el-date-picker
                v-model="examDate"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择考试日期"
                :disabled-date="disablePast"
                style="width: 200px;"
              />
            </el-form-item>
            <el-form-item label="每天时长">
              <el-input-number v-model="dailyMinutes" :min="5" :max="480" :step="5" />
              <span class="form-unit">分钟 / 天</span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="creatingPlan" @click="createPlan">
                生成计划
              </el-button>
            </el-form-item>
          </el-form>

          <el-alert
            v-if="planError"
            type="error"
            :closable="false"
            show-icon
            :title="planError"
          />

          <EmptyState
            v-if="planState === 'loading'"
            state="loading"
            text="正在按薄弱度 / 重要度 / 到期紧迫度排期…"
          />
          <EmptyState
            v-else-if="!plan"
            state="empty"
            text="填考试日期与每天可用时长，生成从今天到考前的每日任务表"
          />

          <template v-else>
            <div class="plan-summary">
              共 <b>{{ plan.days.length }}</b> 天，平均每天
              <b>{{ avgMinutes }}</b> 分钟；权重：薄弱 {{ weights.weakness }} /
              重要度 {{ weights.importance }} / 到期 {{ weights.urgency }}
            </div>

            <div class="plan-days">
              <div v-for="day in plan.days" :key="day.date" class="plan-day">
                <div class="plan-day__head">
                  <span class="plan-day__date">{{ day.date }}</span>
                  <el-tag size="small" type="info">{{ day.total_minutes }} 分钟</el-tag>
                </div>
                <el-empty
                  v-if="!day.items || day.items.length === 0"
                  description="这一天没有安排任务"
                  :image-size="60"
                />
                <ul v-else class="plan-items">
                  <li v-for="(it, i) in day.items" :key="i" class="plan-item"
                      :class="{ 'plan-item--done': isDone(day.date, it.knowledge_name) }">
                    <!-- B02：任务可勾选完成。只存本地（localStorage），不引入新的后端接口与表 -->
                    <el-checkbox
                      :model-value="isDone(day.date, it.knowledge_name)"
                      @change="toggleDone(day.date, it.knowledge_name)"
                      style="margin-right: 8px;"
                    />
                    <span class="plan-item__name">{{ it.knowledge_name }}</span>
                    <span class="plan-item__minutes">{{ it.minutes }} 分钟</span>
                    <span class="plan-item__reason">{{ it.reason }}</span>
                  </li>
                </ul>
              </div>
            </div>
          </template>
        </el-card>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/utils/http'
import PageHeader from '@/components/PageHeader.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()

const activeTab = ref('pack')

const sessions = ref([])
const loadingSessions = ref(false)
const sessionId = ref(null)

// —— K1 复习包 ——
const creatingPack = ref(false)
const exporting = ref(false)
const packId = ref(null)
const chapters = ref([])
const generatedAt = ref('')
const packState = ref('idle') // idle | loading | error
const packError = ref('')

// —— K2 冲刺计划 ——
const examDate = ref('')
const dailyMinutes = ref(60)
const creatingPlan = ref(false)
const plan = ref(null)

// B02：完成状态存 localStorage，键里带 session 与日期，避免不同任务互相污染
const doneMap = ref({})

function doneKey(day, name) {
  return `${sessionId.value}|${day}|${name}`
}
function loadDone() {
  try {
    doneMap.value = JSON.parse(localStorage.getItem('reviewPlanDone') || '{}')
  } catch {
    doneMap.value = {}
  }
}
function isDone(day, name) {
  return Boolean(doneMap.value[doneKey(day, name)])
}
function toggleDone(day, name) {
  const key = doneKey(day, name)
  const next = { ...doneMap.value }
  if (next[key]) delete next[key]
  else next[key] = true
  doneMap.value = next
  localStorage.setItem('reviewPlanDone', JSON.stringify(next))
}
const planState = ref('idle')
const planError = ref('')

const weights = computed(() => plan.value?.weights || { weakness: 0.5, importance: 0.3, urgency: 0.2 })

const avgMinutes = computed(() => {
  const days = plan.value?.days || []
  if (days.length === 0) return 0
  const total = days.reduce((sum, d) => sum + (Number(d.total_minutes) || 0), 0)
  return Math.round(total / days.length)
})

const CHAPTER_TITLES = {
  notes: '一、笔记要点',
  points: '二、考点清单',
  mindmap: '三、思维导图',
  quiz: '四、自测卷',
  wrong: '五、错题清单'
}

function chapterTitle(key) {
  return CHAPTER_TITLES[key] || key
}

function disablePast(date) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return date.getTime() < today.getTime()
}

onMounted(async () => {
  loadDone()
  await loadSessions()
  // 从结果页 / 自测页带 ?session= 进来时预选任务
  const fromQuery = Number(route.query.session)
  if (fromQuery && sessions.value.some(s => s.session_id === fromQuery)) {
    sessionId.value = fromQuery
  }
})

async function loadSessions() {
  loadingSessions.value = true
  try {
    const list = await http.get('/sessions')
    sessions.value = (list || []).filter(s => ['success', 'partial'].includes(s.status))
    if (sessionId.value === null && sessions.value.length > 0) {
      sessionId.value = sessions.value[0].session_id
    }
  } catch (e) {
    ElMessage.error('读取任务列表失败：' + (e?.message || '网络错误'))
  } finally {
    loadingSessions.value = false
  }
}

// ---------------------------------------------------------------- K1
async function createPack() {
  if (!sessionId.value) return ElMessage.warning('请先选择一个整理任务')
  creatingPack.value = true
  packState.value = 'loading'
  packError.value = ''
  try {
    // POST /api/sessions/{id}/review-pack（无 body 时后端按默认 include_mindmap=true 聚合）
    const data = await http.post(`/sessions/${sessionId.value}/review-pack`, {})
    packId.value = data.pack_id
    chapters.value = data.chapters || []
    generatedAt.value = data.generated_at || ''
    packState.value = 'idle'
    ElMessage.success('复习包已生成')
  } catch (e) {
    // 409：同一 session 正在生成中；404：任务不存在或不属于本人
    packError.value = e?.response?.status === 409
      ? '这个任务正在生成复习包，等几秒再点一次'
      : (e?.message || '生成失败，请稍后重试')
    packState.value = 'error'
  } finally {
    creatingPack.value = false
  }
}

async function exportPack() {
  if (!packId.value) return
  exporting.value = true
  try {
    // 拦截器对 blob 已做特殊处理，返回值就是 Blob
    const blob = await http.get(`/review-packs/${packId.value}/export`, {
      params: { fmt: 'docx' },
      responseType: 'blob'
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    const course = sessions.value.find(s => s.session_id === sessionId.value)?.course_name || '课程'
    a.href = url
    a.download = `${String(course).replace(/[\\/:*?"<>|]/g, '_')}-复习包-v1.3.0.docx`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    ElMessage.success(`已导出 ${a.download}`)
  } catch (e) {
    if (!e?.message) ElMessage.error('导出失败，请稍后重试')
  } finally {
    exporting.value = false
  }
}

// ---------------------------------------------------------------- K2
async function createPlan() {
  if (!sessionId.value) return ElMessage.warning('请先选择一个整理任务')
  if (!examDate.value) return ElMessage.warning('请先选择考试日期')
  creatingPlan.value = true
  planState.value = 'loading'
  planError.value = ''
  try {
    // POST /api/sessions/{id}/review-plan
    const data = await http.post(`/sessions/${sessionId.value}/review-plan`, {
      exam_date: examDate.value,
      daily_minutes: dailyMinutes.value
    })
    plan.value = data
    planState.value = 'idle'
  } catch (e) {
    // 400：考试日期早于今天 / 时长 ≤ 0；404：任务不存在
    const status = e?.response?.status
    if (status === 400) {
      planError.value = e?.message || '考试日期或每日时长不合法'
    } else if (status === 404) {
      planError.value = '任务不存在或不属于本人'
    } else {
      planError.value = e?.message || '生成计划失败，请稍后重试'
    }
    planState.value = 'idle'
    plan.value = null
  } finally {
    creatingPlan.value = false
  }
}
</script>

<style scoped>
.page {
  max-width: 980px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-5) var(--space-10);
}

.tabs {
  margin-top: var(--space-2);
}

.toolbar {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex-wrap: wrap;
  margin-bottom: var(--space-4);
}

.toolbar__meta {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

/* —— 五章卡片 —— */
.chapter-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-3);
}

.chapter {
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-md);
  padding: var(--space-4);
  background: var(--color-bg-elevated);
}

.chapter.is-empty {
  background: var(--color-bg-page);
}

.chapter__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
}

.chapter__title {
  font-weight: 600;
  color: var(--color-text-primary);
}

.chapter__body {
  margin: 0;
  font-size: var(--font-size-sm);
  line-height: 1.6;
  color: var(--color-text-secondary);
}

/* —— 冲刺计划 —— */
.plan-form {
  margin-bottom: var(--space-2);
}

.form-unit {
  margin-left: var(--space-2);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.plan-summary {
  font-size: var(--font-size-base);
  color: var(--color-text-regular);
  margin-bottom: var(--space-4);
}

.plan-summary b {
  color: var(--color-primary);
}

.plan-days {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--space-3);
}

.plan-day {
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-md);
  padding: var(--space-4);
  background: var(--color-bg-elevated);
}

.plan-day__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-3);
}

.plan-day__date {
  font-weight: 600;
  color: var(--color-text-primary);
}

.plan-items {
  list-style: none;
  margin: 0;
  padding: 0;
}

.plan-item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  padding: var(--space-2) 0;
  border-top: 1px solid var(--color-border-light);
}

.plan-item__name {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
}

.plan-item__minutes {
  font-size: var(--font-size-sm);
  color: var(--color-primary);
}

.plan-item__reason {
  flex-basis: 100%;
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.6;
}
</style>
