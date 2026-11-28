<template>
  <div class="lab">
    <header class="lab-head">
      <div>
        <p class="lab-eyebrow">组件自测页 · 非正式页面</p>
        <h2>EvidenceDrawer / TraceTimeline / MindMapGraph / DemoGuide</h2>
        <p class="lab-desc">
          这个页面只用来验证四个组件本身，不接真实数据。出处抽屉走 <code>mock:</code> 前缀的假数据，
          接口上线后把 <code>chunkKey</code> 换成真实值即可。
        </p>
      </div>
      <el-button type="primary" plain @click="guideOpen = !guideOpen">
        {{ guideOpen ? '关闭演示向导' : '打开演示向导' }}
      </el-button>
    </header>

    <section class="lab-card">
      <h3>1. 出处抽屉 · 三个入口</h3>
      <p class="lab-note">演示时讲这五个：正常命中两次、含公式符号、引文被改写、引文编造。</p>
      <div class="lab-row">
        <button
          v-for="entry in entries"
          :key="entry.key"
          type="button"
          class="lab-chip"
          @click="openEvidence(entry)"
        >
          <span class="lab-chip-tag">{{ entry.where }}</span>
          {{ entry.label }}
        </button>
      </div>
    </section>

    <section class="lab-card">
      <h3>2. 轨迹时间线 · 正常 / 中途失败</h3>
      <div class="lab-row">
        <el-radio-group v-model="scene" size="small">
          <el-radio-button value="ok">全部成功</el-radio-button>
          <el-radio-button value="fail">第 3 阶段失败</el-radio-button>
        </el-radio-group>
      </div>
      <TraceTimeline :events="events" />
    </section>

    <section class="lab-card">
      <h3>3. 导图节点定位</h3>
      <p class="lab-note">点按钮从外部指定节点，组件应自动展开祖先、居中并画出虚线高亮框。</p>
      <div class="lab-row">
        <el-button
          v-for="node in focusTargets"
          :key="node.id"
          size="small"
          @click="focusId = node.id"
        >
          {{ node.label }}
        </el-button>
      </div>
      <MindMapGraph :tree="tree" :focus-node-id="focusId" />
    </section>

    <EvidenceDrawer v-model="drawerOpen" :chunk-key="activeKey" :seed="activeSeed" />
    <DemoGuide v-model="guideOpen" />
  </div>
</template>

<script setup>
/**
 * 庄剑钇的组件自测页（/dev/zjy）。
 * 只用于开发期验证与截图取证，合入主干前可以整页删除，不影响任何正式路由。
 */
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import EvidenceDrawer from '@/components/EvidenceDrawer.vue'
import TraceTimeline from '@/components/TraceTimeline.vue'
import MindMapGraph from '@/components/MindMapGraph.vue'
import DemoGuide from '@/components/DemoGuide.vue'

const route = useRoute()
const drawerOpen = ref(false)
const activeKey = ref('')
const guideOpen = ref(false)
const scene = ref('ok')
const focusId = ref('')

// 便于截图和复现某一状态：?open=mock:c1&scene=fail&focus=kp-4&guide=1
onMounted(() => {
  if (route.query.open) {
    const entry = entries.find((item) => item.key === String(route.query.open))
    if (entry) openEvidence(entry)
    else {
      activeKey.value = String(route.query.open)
      drawerOpen.value = true
    }
  }
  if (route.query.scene === 'fail') scene.value = 'fail'
  if (route.query.focus) focusId.value = String(route.query.focus)
  if (route.query.guide === '1') guideOpen.value = true
})

const entries = [
  { where: '结果页', label: '导数与单调性的关系', key: 'mock:c1', quote: '可导必连续，但连续不一定可导', page: 14, source: '高等数学_第三章_导数与微分.pdf' },
  { where: '结果页', label: '软件配置管理的五项任务', key: 'mock:c2', quote: '软件配置管理的主要任务包括配置标识、版本控制、变更控制、配置审计和状态报告五个方面', page: 8, source: '软件工程_第4章_软件配置管理.pdf' },
  { where: '自测题', label: '特征多项式与特征值', key: 'mock:c3', quote: '特征多项式 |λE - A| = 0 的根即为 A 的全部特征值', page: 22, source: '线性代数_第五章_特征值与特征向量.pdf' },
  { where: '自测题', label: '引文被改写（标点差异）', key: 'mock:c4', quote: '特征多项式λE-A=0的根即为A的全部特征值', page: 22, source: '线性代数_第五章_特征值与特征向量.pdf' },
  { where: '错题本', label: '引文在原文中不存在', key: 'mock:c5', quote: '导数就是函数的积分', page: 14, source: '高等数学_第三章_导数与微分.pdf' }
]

const activeSeed = ref(null)

// 真实调用形态：seed 就是结果页 / 自测题 / 错题本里现有的那条 evidence
function openEvidence(entry) {
  activeKey.value = entry.key
  activeSeed.value = { quote: entry.quote, page_num: entry.page, source_file: entry.source }
  drawerOpen.value = true
}

const events = computed(() => {
  const base = [
    { seq: 1, stage: '解析课件', status: 'success', message: '识别 68 页，提取 312 个文本块', started_at: '2026-11-22T09:31:02', ended_at: '2026-11-22T09:31:09' },
    { seq: 2, stage: '分块与索引', status: 'success', message: '写入 312 条分块，建立全文索引', started_at: '2026-11-22T09:31:09', ended_at: '2026-11-22T09:31:14' },
    { seq: 3, stage: '抽取知识点', status: 'success', message: '抽取 12 个知识点，其中 1 条待人工确认', started_at: '2026-11-22T09:31:14', ended_at: '2026-11-22T09:32:03' },
    { seq: 4, stage: '证据回查', status: 'success', message: '12 条引文全部在原文中命中', started_at: '2026-11-22T09:32:03', ended_at: '2026-11-22T09:32:11' },
    { seq: 5, stage: '生成笔记', status: 'success', message: '按 3 个章节归并，输出结构化笔记', started_at: '2026-11-22T09:32:11', ended_at: '2026-11-22T09:32:26' }
  ]
  if (scene.value === 'ok') return base
  return base.map((event, index) => {
    if (index < 2) return event
    if (index === 2) {
      return {
        ...event,
        status: 'failed',
        message: '模型返回格式错误：第 3 次重试仍无法解析 JSON',
        detail: 'error_kind=parse_error, attempts=3, model=qwen-max'
      }
    }
    return { ...event, status: 'pending', message: '', started_at: null, ended_at: null }
  })
})

const tree = {
  id: 'course',
  name: '高等数学',
  summary: '第三章 导数与微分',
  children: [
    {
      id: 'ch3',
      name: '第三章 导数与微分',
      children: [
        { id: 'kp-1', name: '导数的定义', summary: '差商的极限', evidence_page: 12, evidence_chunk_key: 'mock:c1' },
        { id: 'kp-2', name: '导数的几何意义', summary: '切线斜率', evidence_page: 14, evidence_chunk_key: 'mock:c1' },
        {
          id: 'kp-3',
          name: '可导与连续',
          summary: '可导必连续，连续不一定可导',
          evidence_page: 14,
          evidence_chunk_key: 'mock:c1',
          children: [
            { id: 'kp-3-1', name: '反例：绝对值函数', summary: 'y=|x| 在 x=0 不可导', evidence_page: 15 }
          ]
        }
      ]
    },
    {
      id: 'ch4',
      name: '第四章 微分中值定理',
      children: [
        { id: 'kp-4', name: '罗尔定理', summary: '三个条件缺一不可', evidence_page: 31 },
        { id: 'kp-5', name: '拉格朗日中值定理', summary: '罗尔定理的推广', evidence_page: 33 }
      ]
    }
  ]
}

const focusTargets = [
  { id: 'kp-3-1', label: '深层节点 kp-3-1' },
  { id: 'kp-4', label: '第四章 kp-4' },
  { id: 'ch4', label: '章节节点 ch4' }
]
</script>

<style scoped>
.lab { max-width: 1040px; margin: 0 auto; padding: 8px 4px 60px; }
.lab-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 20px; }
.lab-eyebrow { margin: 0; font-size: 12px; font-weight: 600; letter-spacing: .06em; color: #97a1ae; }
.lab-head h2 { margin: 6px 0 8px; font-size: 20px; color: #1f2937; }
.lab-desc { margin: 0; max-width: 640px; font-size: 13px; line-height: 1.85; color: #5b6675; }
.lab-desc code { padding: 1px 5px; border-radius: 4px; background: #eef2f7; font-family: Consolas, monospace; font-size: 12px; }
.lab-card { margin-bottom: 20px; padding: 20px 22px; border-radius: 14px; background: rgba(255, 255, 255, .78); border: 1px solid rgba(255, 255, 255, .7); box-shadow: 0 8px 24px rgba(24, 39, 75, .08); }
.lab-card h3 { margin: 0 0 6px; font-size: 15px; color: #1f2937; }
.lab-note { margin: 0 0 14px; font-size: 12px; line-height: 1.8; color: #6b7280; }
.lab-row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
.lab-chip { display: inline-flex; align-items: center; gap: 8px; padding: 9px 13px; border-radius: 10px; border: 1px solid #dfe7f1; background: #fff; cursor: pointer; font-size: 13px; color: #24374d; transition: border-color .18s ease, box-shadow .18s ease; }
.lab-chip:hover { border-color: #7fb2f0; box-shadow: 0 4px 14px rgba(64, 158, 255, .16); }
.lab-chip-tag { padding: 1px 7px; border-radius: 999px; background: #eef4ff; color: #3d6dae; font-size: 11px; }
</style>
