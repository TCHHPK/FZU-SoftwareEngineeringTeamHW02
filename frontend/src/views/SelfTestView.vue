<template>
  <div class="page">
    <PageHeader
      title="智能自测"
      subtitle="选一份已整理好的课件，系统按你选的题型与题量出题；交卷后逐题对照我的答案与正确答案。"
    />

    <!-- 第一步：选任务、组卷 -->
    <el-card v-if="!paper" class="glass-card" shadow="never">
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

        <el-form-item label="题型">
          <el-checkbox-group v-model="questionTypes">
            <el-checkbox value="single">单选题</el-checkbox>
            <el-checkbox value="judge">判断题</el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item label="题量">
          <el-select v-model="questionCount" style="width: 120px;">
            <el-option :value="3" label="3 题" />
            <el-option :value="5" label="5 题" />
            <el-option :value="8" label="8 题" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            :loading="creating"
            :disabled="questionTypes.length === 0"
            @click="createTest"
          >生成自测</el-button>
          <span v-if="questionTypes.length === 0" class="form-tip">至少选一种题型</span>
        </el-form-item>
      </el-form>

      <!-- 空态分两种：真没任务 vs 有任务但都失败了。
           后者只说「还没有已完成的任务」会让人以为功能坏了（admin 账号就是 6 个 failed）。 -->
      <EmptyState
        v-if="!loadingSessions && sessions.length === 0 && !hasAnyTask"
        state="empty"
        text="还没有整理任务：先上传一份课件并整理完成，再来做自测"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>

      <el-alert
        v-else-if="!loadingSessions && sessions.length === 0"
        type="warning"
        :closable="false"
        show-icon
        :title="`你有 ${taskStats.total} 个整理任务，但没有一个处于可自测状态`"
        style="margin-top: 12px;"
      >
        <div style="margin-bottom: 8px;">
          失败 {{ taskStats.failed }} 个、整理中 {{ taskStats.running }} 个。
          自测只能基于<b>整理成功</b>的任务出题。
        </div>
        <el-button size="small" @click="router.push('/sessions')">去历史任务查看失败原因</el-button>
        <el-button size="small" type="primary" @click="router.push('/upload')">重新上传课件</el-button>
      </el-alert>

      <!-- 历史自测：刷新页面后也能找回做过的卷子，点「查看」直接回到逐题对照 -->
      <div v-if="history.length" style="margin-top: 24px;">
        <el-divider content-position="left">历史自测</el-divider>
        <el-table :data="history" size="small" style="width: 100%;">
          <el-table-column label="#" width="70">
            <template #default="{ row }">#{{ row.test_id }}</template>
          </el-table-column>
          <el-table-column prop="course_name" label="课程" min-width="140" />
          <el-table-column label="题量" width="80">
            <template #default="{ row }">{{ row.question_count }} 题</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === 'graded' ? 'success' : 'info'">
                {{ row.status === 'graded' ? '已判分' : (row.status === 'ready' ? '待作答' : row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="得分" width="80">
            <template #default="{ row }">{{ row.status === 'graded' ? row.score : '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button size="small" :disabled="row.status !== 'graded'"
                         @click="openHistory(row)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <!-- 第二步：答题（左侧答题卡 + 右侧题目） -->
    <el-card v-else-if="!result" class="glass-card" shadow="never">
      <div class="paper-layout">
        <!-- 答题卡 -->
        <aside class="sheet">
          <div class="sheet__title">
            答题卡
            <span class="sheet__count">已答 {{ answeredCount }} / {{ paper.items.length }}</span>
          </div>
          <div class="sheet__grid">
            <button
              v-for="(item, i) in paper.items"
              :key="item.item_id"
              type="button"
              class="sheet__cell"
              :class="{
                'is-done': !!answers[i],
                'is-active': i === currentIndex
              }"
              :title="`第 ${i + 1} 题${answers[i] ? '（已答）' : '（未答）'}`"
              @click="currentIndex = i"
            >{{ i + 1 }}</button>
          </div>
          <div class="sheet__legend">
            <span class="legend-dot is-done" />已答
            <span class="legend-dot is-blank" />未答
          </div>
        </aside>

        <!-- 题目 -->
        <section class="paper-main">
          <div class="paper-head">
            <span>第 {{ currentIndex + 1 }} / {{ paper.items.length }} 题</span>
            <div class="paper-head__tags">
              <el-tag size="small" type="info">
                {{ currentItem.question_type === 'judge' ? '判断题' : '单选题' }}
              </el-tag>
              <el-tag v-if="currentItem.knowledge_name" type="info" size="small">
                {{ currentItem.knowledge_name }}
              </el-tag>
              <!-- 入口 ②：答题时就能看出处（不必等交卷） -->
              <el-tag
                v-if="currentItem.evidence_page || currentItem.evidence_chunk_key"
                type="info"
                size="small"
                class="evidence-trigger"
                role="button"
                tabindex="0"
                @click="openItemEvidence(currentItem)"
                @keydown.enter.prevent="openItemEvidence(currentItem)"
              >
                出处：{{ locText(currentItem) }}
              </el-tag>
            </div>
          </div>

          <div class="stem">{{ currentItem.stem }}</div>

          <el-radio-group v-model="answers[currentIndex]" class="options">
            <el-radio
              v-for="opt in optionsOf(currentItem)"
              :key="opt.value"
              :label="opt.value"
              :value="opt.value"
              border
            >
              {{ opt.label }}
            </el-radio>
          </el-radio-group>

          <div class="actions">
            <el-button :disabled="currentIndex === 0" @click="currentIndex--">上一题</el-button>
            <el-button
              v-if="currentIndex < paper.items.length - 1"
              type="primary"
              @click="currentIndex++"
            >下一题</el-button>
            <el-button
              v-else
              type="success"
              :loading="submitting"
              :disabled="answeredCount < paper.items.length"
              @click="submit"
            >交卷</el-button>
            <el-button
              v-if="answeredCount < paper.items.length"
              text
              type="primary"
              @click="jumpToFirstUnanswered"
            >跳到未答题</el-button>
          </div>
        </section>
      </div>
    </el-card>

    <!-- 第三步：批改结果 + 逐题对照 -->
    <el-card v-else class="glass-card" shadow="never">
      <div class="score-line">
        得分 <b>{{ result.score }}</b> / 100
        <span class="score-sub">
          答对 {{ result.correct_count }} 题，答错 {{ result.wrong_count }} 题
        </span>
      </div>

      <el-alert
        v-if="shortfallText"
        type="warning"
        :closable="false"
        show-icon
        :title="shortfallText"
        description="后端按可用知识点出了实际题数，未静默改写你要的题量（A32 修复口径）。"
        style="margin-bottom: 16px;"
      />

      <div class="compare-head">
        <span>逐题对照</span>
        <span class="compare-head__tip">同一题内并列显示「我的答案」与「正确答案」</span>
      </div>

      <div v-for="(item, i) in result.items" :key="item.item_id" class="result-item">
        <div class="result-head">
          <el-tag :type="item.is_correct ? 'success' : 'danger'" size="small">
            {{ item.is_correct ? '答对' : '答错' }}
          </el-tag>
          <span>第 {{ i + 1 }} 题</span>
          <!-- 入口 ②：点出处标签打开抽屉。自测题只存了 chunk_key 与页码，没有原句，所以抽屉里不高亮 -->
          <el-tag
            v-if="item.evidence_page || item.evidence_chunk_key"
            type="info"
            size="small"
            class="evidence-trigger"
            role="button"
            tabindex="0"
            @click="openItemEvidence(item)"
            @keydown.enter.prevent="openItemEvidence(item)"
          >
            出处：第 {{ item.evidence_page }} 页
          </el-tag>
        </div>

        <div class="result-stem">{{ stemOf(item.item_id) }}</div>

        <div class="result-answers">
          <div class="answer-cell" :class="item.is_correct ? 'is-right' : 'is-wrong'">
            <span class="answer-cell__label">我的答案</span>
            <b>{{ myAnswerOf(item.item_id) }}</b>
          </div>
          <div class="answer-cell is-correct">
            <span class="answer-cell__label">正确答案</span>
            <b>{{ item.correct_answer }}</b>
          </div>
        </div>

        <div class="result-analysis">{{ item.analysis || '（后端未返回解析）' }}</div>
      </div>

      <div class="actions">
        <el-button type="primary" @click="reset">再测一次</el-button>
        <el-button type="success" plain @click="router.push('/wrong-book')">去错题本</el-button>
        <el-button @click="router.push({ path: '/review-pack', query: { session: sessionId } })">
          生成复习包
        </el-button>
      </div>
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

import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/utils/http'
import PageHeader from '@/components/PageHeader.vue'
import EmptyState from '@/components/EmptyState.vue'
import { openEvidence } from '@/utils/evidenceBus'

// 题目只带 evidence_chunk_key / evidence_page 两个平铺字段，
// 抽屉认的是 evidence 对象，这里转一道，页面别处不用改。
function openItemEvidence(item) {
  openEvidence({
    chunk_key: item?.evidence_chunk_key || '',
    page_num: item?.evidence_page ?? null
  })
}

const router = useRouter()

const sessions = ref([])
const history = ref([])          // 历史自测列表（GET /api/self-tests）
const allSessions = ref([])      // 全部任务（含失败/进行中），用于把空态说清楚

const hasAnyTask = computed(() => allSessions.value.length > 0)
const taskStats = computed(() => {
  const list = allSessions.value || []
  return {
    total: list.length,
    failed: list.filter(s => s.status === 'failed').length,
    running: list.filter(s => !['success', 'partial', 'failed'].includes(s.status)).length,
  }
})
const loadingSessions = ref(false)
const sessionId = ref(null)
const questionCount = ref(5)
// 题型：与契约 SelfTestCreate.question_types 一致（single | judge）
const questionTypes = ref(['single'])

const creating = ref(false)
const submitting = ref(false)

const paper = ref(null) // 取卷结果：{ test_id, status, target_count, actual_count, shortfall, items }
const currentIndex = ref(0)
const answers = reactive([]) // 与 paper.items 一一对应
const result = ref(null) // 交卷结果：{ score, correct_count, wrong_count, items }

const currentItem = computed(() =>
  paper.value ? (paper.value.items[currentIndex.value] || {}) : {}
)

const answeredCount = computed(() => answers.filter(a => !!a).length)

// A32：题数不足时不再静默改写，后端用 target/actual/shortfall 三个字段标明
const shortfallText = computed(() => {
  const p = paper.value
  if (!p || !p.shortfall) return ''
  return `你要 ${p.target_count || p.question_count} 题，实际出了 ${p.actual_count || p.items?.length || 0} 题（知识点不足）`
})

onMounted(() => {
  loadSessions()
  loadHistory()
})

async function loadSessions() {
  loadingSessions.value = true
  try {
    const list = await http.get('/sessions')
    allSessions.value = list || []
    // 只有整理完成（success / partial）的任务才能做自测
    sessions.value = (list || []).filter(s => ['success', 'partial'].includes(s.status))
  } catch (e) {
    ElMessage.error('读取任务列表失败：' + (e?.message || '网络错误'))
  } finally {
    loadingSessions.value = false
  }
}

async function createTest() {
  if (!sessionId.value) return ElMessage.warning('请先选择一个整理任务')
  if (questionTypes.value.length === 0) return ElMessage.warning('至少选一种题型')

  creating.value = true
  try {
    // 组卷：POST /api/self-tests → 立刻返回 test_id（出题在后台跑）
    const created = await http.post('/self-tests', {
      session_id: sessionId.value,
      question_count: questionCount.value,
      question_types: questionTypes.value,
      scope_text: ''
    })
    // 取卷：GET /api/self-tests/{id}（答案不下发），轮询到 ready 为止，最多等 20 秒
    paper.value = await http.get(`/self-tests/${created.test_id}`)
    let tries = 0
    while (!['ready', 'graded', 'failed'].includes(paper.value?.status) && tries < 40) {
      await new Promise(resolve => setTimeout(resolve, 500))
      paper.value = await http.get(`/self-tests/${created.test_id}`)
      tries += 1
    }
    if (paper.value?.status === 'failed') {
      throw new Error(paper.value.error_message || '出题失败，请重新组卷')
    }
    if (!paper.value?.items?.length) {
      throw new Error('题目还在生成中，请稍后重试')
    }
    if (paper.value.shortfall) {
      ElMessage.warning(shortfallText.value)
    }

    currentIndex.value = 0
    answers.length = paper.value.items.length
    answers.fill('')
    result.value = null
  } catch (e) {
    ElMessage.error('生成自测失败：' + (e?.message || '网络错误'))
  } finally {
    creating.value = false
  }
}

// 把一道题转成单选项：
// - 判断题固定「对 / 错」
// - 单选题把 "A xxx" 取首字母作为提交值（与契约示例 answer:"B" 一致）
function optionsOf(item) {
  if (item.question_type === 'judge') {
    return [
      { value: '对', label: '对' },
      { value: '错', label: '错' }
    ]
  }
  return (item.options || []).map((text, i) => {
    const s = String(text)
    const m = s.match(/^\s*([A-Da-d])[.、．\s]/)
    const value = m ? m[1].toUpperCase() : String.fromCharCode(65 + i)
    return { value, label: s }
  })
}

function jumpToFirstUnanswered() {
  const i = answers.findIndex(a => !a)
  if (i >= 0) currentIndex.value = i
}

async function submit() {
  if (answeredCount.value < paper.value.items.length) {
    return ElMessage.warning('还有题目没作答，先补全再交卷')
  }
  submitting.value = true
  try {
    // 交卷：POST /api/self-tests/{id}/submit
    // A30：仅 ready 判分；submitted 冲突返回 409，graded 幂等返回原判分结果
    result.value = await http.post(`/self-tests/${paper.value.test_id}/submit`, {
      answers: paper.value.items.map((item, i) => ({
        item_id: item.item_id,
        answer: answers[i]
      }))
    })
    ElMessage.success('交卷成功')
      loadHistory()
  } catch (e) {
    const msg = String(e?.message || '')
    if (e?.response?.status === 409 || msg.includes('冲突') || msg.includes('状态')) {
      ElMessage.warning('这张卷已交过或仍在判分，请刷新取回原判分结果')
    }
  } finally {
    submitting.value = false
  }
}

// 逐题对照用：取我在卷面上的作答（交卷后后端不回传我的答案，从前端 answers 取）
function myAnswerOf(itemId) {
  const i = paper.value?.items?.findIndex(x => x.item_id === itemId) ?? -1
  if (i < 0) return '未作答'
  return answers[i] || '未作答'
}

function stemOf(itemId) {
  const q = paper.value?.items.find(x => x.item_id === itemId)
  return q?.stem || ''
}

// 打开一份历史卷：get_test 在 graded 状态下会带 user_answer / correct_answer，
// 直接塞进 paper 与 result 就能复用现有的「逐题对照」渲染。
async function openHistory(row) {
  try {
    const data = await http.get(`/self-tests/${row.test_id}`)
    paper.value = data
    result.value = data
  } catch (e) {
    ElMessage.error('打开历史自测失败：' + (e?.response?.data?.message || e?.message || '网络错误'))
  }
}

async function loadHistory() {
  try {
    history.value = (await http.get('/self-tests')) || []
  } catch {
    history.value = []
  }
}

function reset() {
  paper.value = null
  result.value = null
  currentIndex.value = 0
  answers.length = 0
}
</script>

<style scoped>
.page {
  max-width: 980px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-5) var(--space-10);
}

.form-tip {
  margin-left: var(--space-3);
  font-size: var(--font-size-sm);
  color: var(--color-danger);
}

/* —— 答题区两栏 —— */
.paper-layout {
  display: grid;
  grid-template-columns: 180px 1fr;
  gap: var(--space-6);
  align-items: start;
}

@media (max-width: 720px) {
  .paper-layout {
    grid-template-columns: 1fr;
  }
}

/* —— 答题卡 —— */
.sheet {
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-md);
  padding: var(--space-4);
  background: var(--color-bg-elevated);
}

.sheet__title {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
  font-size: var(--font-size-base);
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: var(--space-3);
}

.sheet__count {
  font-size: var(--font-size-sm);
  font-weight: 400;
  color: var(--color-text-secondary);
}

.sheet__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(34px, 1fr));
  gap: var(--space-2);
}

.sheet__cell {
  width: 100%;
  aspect-ratio: 1 / 1;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-bg-elevated);
  color: var(--color-text-regular);
  font-size: var(--font-size-base);
  cursor: pointer;
  transition: background-color var(--transition-fast), border-color var(--transition-fast);
}

.sheet__cell:hover {
  border-color: var(--color-primary-light);
}

.sheet__cell.is-done {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: var(--color-bg-elevated);
}

.sheet__cell.is-active {
  outline: 2px solid var(--color-primary-dark);
  outline-offset: 1px;
}

.sheet__legend {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: var(--radius-full);
  display: inline-block;
}

.legend-dot.is-done {
  background: var(--color-primary);
}

.legend-dot.is-blank {
  background: var(--color-bg-elevated);
  border: 1px solid var(--color-border);
}

/* —— 题目区 —— */
.paper-main {
  min-width: 0;
}

.paper-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
  color: var(--color-text-regular);
}

.paper-head__tags {
  display: flex;
  gap: var(--space-2);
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
  margin-top: var(--space-6);
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
}

/* —— 结果区 —— */
.score-line {
  font-size: var(--font-size-lg);
  margin-bottom: var(--space-5);
}

.score-line b {
  font-size: var(--font-size-title);
  color: var(--color-primary);
}

.score-sub {
  margin-left: var(--space-4);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.compare-head {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
  font-weight: 600;
  color: var(--color-text-primary);
}

.compare-head__tip {
  font-size: var(--font-size-sm);
  font-weight: 400;
  color: var(--color-text-secondary);
}

.result-item {
  padding: var(--space-4);
  margin-bottom: var(--space-3);
  background: var(--color-bg-glass-strong);
  border: 1px solid var(--color-border-light);
  border-radius: var(--radius-md);
}

.result-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.result-stem {
  color: var(--color-text-primary);
  margin-bottom: var(--space-2);
  line-height: 1.6;
}

.result-answers {
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
  margin-bottom: var(--space-2);
}

.answer-cell {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  border: 1px solid var(--color-border-light);
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
}

.answer-cell__label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.answer-cell.is-right {
  border-color: var(--color-success);
}

.answer-cell.is-wrong {
  border-color: var(--color-danger);
}

.answer-cell.is-wrong b {
  color: var(--color-danger);
}

.answer-cell.is-correct {
  border-color: var(--color-success);
  background: var(--color-bg-elevated);
}

.answer-cell.is-correct b {
  color: var(--color-success);
}

.result-analysis {
  color: var(--color-text-regular);
  font-size: var(--font-size-sm);
  line-height: 1.7;
}
</style>
