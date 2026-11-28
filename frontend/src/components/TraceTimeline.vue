<template>
  <section class="tl" aria-label="任务执行轨迹">
    <header class="tl-head">
      <div>
        <span class="tl-eyebrow">执行轨迹</span>
        <h3 class="tl-title">{{ failedCount ? '中途有阶段失败' : '每个阶段的实际耗时' }}</h3>
      </div>
      <span class="tl-count">{{ items.length }} 个阶段</span>
    </header>

    <p v-if="loading && !items.length" class="tl-placeholder">正在读取轨迹…</p>
    <p v-else-if="!items.length" class="tl-placeholder">
      {{ error || '这条任务还没有阶段记录，可能是刚开始处理。' }}
    </p>

    <ol v-else class="tl-list">
      <li v-for="item in items" :key="item.seq" class="tl-item" :class="`is-${item.tone}`">
        <span class="tl-dot" aria-hidden="true"></span>
        <div class="tl-body">
          <div class="tl-row">
            <strong class="tl-stage">{{ item.label }}</strong>
            <span v-if="item.durationText" class="tl-time">{{ item.durationText }}</span>
            <span class="tl-badge">{{ item.statusText }}</span>
          </div>
          <p v-if="item.message" class="tl-msg">{{ item.message }}</p>
          <p v-if="item.detail" class="tl-detail">{{ item.detail }}</p>
        </div>
      </li>
    </ol>
  </section>
</template>

<script setup>
/**
 * 轨迹时间线（K5）。纯展示组件，不发起请求、不改会话状态。
 *
 * 接口契约（陈瑀涵 11.29 交付）：GET /api/sessions/{id}/trace
 *   → [{ seq, stage, status, message, detail, started_at, ended_at }]
 *
 * 红线 C6：阶段名和阶段数量一律由数据决定，组件里不写死任何一个阶段名。
 * 失败阶段只标红，不在这里把任务状态改成 failed —— 状态由后端说了算。
 */
import { computed } from 'vue'

const props = defineProps({
  events: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  // 可选：后端若只给 stage 代号，由调用方传中文名映射，组件不预置任何阶段
  stageLabels: { type: Object, default: () => ({}) }
})

const TONE_BY_STATUS = {
  success: 'done', done: 'done', ok: 'done', completed: 'done', finished: 'done',
  failed: 'failed', fail: 'failed', error: 'failed',
  running: 'active', processing: 'active', active: 'active', in_progress: 'active',
  pending: 'waiting', queued: 'waiting', waiting: 'waiting',
  skipped: 'skip', warning: 'warn', partial: 'warn'
}

const STATUS_TEXT = {
  done: '完成', failed: '失败', active: '进行中', waiting: '等待中', skip: '已跳过', warn: '有告警'
}

// detail 在契约里是 detail_json 反序列化后的对象（工具名、耗时、证据通过/丢弃条数），
// 直接塞进模板会渲染成 [object Object]，这里展开成一行「工具：x · 耗时：1.2 秒」。
const DETAIL_LABELS = {
  tool: '工具', tool_name: '工具', model: '模型',
  elapsed_ms: '耗时', duration_ms: '耗时', cost_ms: '耗时',
  kept: '保留', accepted: '通过', passed: '通过',
  dropped: '丢弃', rejected: '丢弃', discarded: '丢弃',
  total: '总数', count: '条数', evidence: '证据'
}

function detailValue(key, value) {
  if (value === null || value === undefined || value === '') return ''
  if (Array.isArray(value)) return value.length ? value.join('、') : ''
  if (typeof value === 'object') return ''
  if (/_ms$/.test(key) && Number.isFinite(Number(value))) {
    return `${(Number(value) / 1000).toFixed(1)} 秒`
  }
  return String(value)
}

function detailText(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((entry) => detailText(entry)).filter(Boolean).join('　·　')
  }
  const parts = []
  for (const [key, value] of Object.entries(detail)) {
    const text = detailValue(key, value)
    if (!text) continue
    parts.push(`${DETAIL_LABELS[key] || key}：${text}`)
  }
  return parts.join('　·　')
}

function pad(n) {
  return String(n).padStart(2, '0')
}

function clock(iso) {
  if (!iso) return ''
  const time = new Date(iso)
  return Number.isNaN(time.getTime())
    ? '' : `${pad(time.getHours())}:${pad(time.getMinutes())}:${pad(time.getSeconds())}`
}

function durationText(event) {
  let seconds = null
  if (Number.isFinite(event.duration_ms)) seconds = event.duration_ms / 1000
  else if (event.started_at && event.ended_at) {
    const diff = (new Date(event.ended_at) - new Date(event.started_at)) / 1000
    if (Number.isFinite(diff) && diff >= 0) seconds = diff
  }
  if (seconds === null) return clock(event.started_at)
  if (seconds < 1) return `${Math.round(seconds * 1000)} 毫秒`
  if (seconds < 60) return `${seconds.toFixed(1)} 秒`
  const minutes = Math.floor(seconds / 60)
  return `${minutes} 分 ${Math.round(seconds - minutes * 60)} 秒`
}

const items = computed(() => {
  const list = Array.isArray(props.events) ? props.events : []
  return list
    .map((event, index) => {
      const status = String(event?.status || '').toLowerCase()
      const tone = TONE_BY_STATUS[status] || 'waiting'
      return {
        seq: event?.seq ?? index,
        label: props.stageLabels[event?.stage] || event?.stage || `阶段 ${index + 1}`,
        message: event?.message || '',
        detail: detailText(event?.detail),
        tone,
        statusText: STATUS_TEXT[tone] || status || '未知',
        durationText: durationText(event || {})
      }
    })
    .sort((a, b) => Number(a.seq) - Number(b.seq))
})

const failedCount = computed(() => items.value.filter((item) => item.tone === 'failed').length)
</script>

<style scoped>
.tl {
  --tl-text: var(--color-text, var(--cn-color-text, #1f2937));
  --tl-sub: var(--color-text-2, var(--cn-color-text-2, #6b7280));
  --tl-weak: var(--color-text-3, var(--cn-color-text-3, #9ca3af));
  --tl-line: var(--color-border, var(--cn-color-border, #e5e7eb));
  --tl-done: var(--color-success, var(--cn-color-success, #16a34a));
  --tl-failed: var(--color-danger, var(--cn-color-danger, #dc2626));
  --tl-active: var(--color-primary, var(--cn-color-primary, #409eff));
  margin-top: 24px;
  padding: 20px 22px;
  border: 1px solid var(--tl-line);
  border-radius: 14px;
  background: rgba(255, 255, 255, .72);
}
.tl-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.tl-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .06em; color: var(--tl-weak); }
.tl-title { margin: 4px 0 0; font-size: 15px; font-weight: 600; color: var(--tl-text); }
.tl-count { font-size: 12px; color: var(--tl-weak); }
.tl-placeholder { margin: 16px 0 0; font-size: 13px; line-height: 1.8; color: var(--tl-sub); }
.tl-list { list-style: none; margin: 18px 0 0; padding: 0; }
.tl-item { position: relative; display: flex; gap: 14px; padding-bottom: 18px; }
.tl-item:last-child { padding-bottom: 0; }
.tl-item::before { content: ''; position: absolute; left: 5px; top: 16px; bottom: -2px; width: 1px; background: var(--tl-line); }
.tl-item:last-child::before { display: none; }
.tl-dot { position: relative; z-index: 1; flex: 0 0 auto; width: 11px; height: 11px; margin-top: 5px; border-radius: 50%; background: #d1d5db; box-shadow: 0 0 0 3px rgba(255, 255, 255, .9); }
.tl-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tl-stage { font-size: 14px; font-weight: 600; color: var(--tl-text); }
.tl-time { font-size: 12px; color: var(--tl-weak); font-variant-numeric: tabular-nums; }
.tl-badge { font-size: 11px; padding: 1px 7px; border-radius: 999px; background: #f1f3f6; color: var(--tl-sub); }
.tl-msg { margin: 5px 0 0; font-size: 13px; line-height: 1.75; color: var(--tl-sub); }
.tl-detail { margin: 4px 0 0; font-size: 12px; line-height: 1.7; color: var(--tl-weak); white-space: pre-wrap; }
.tl-item.is-done .tl-dot { background: var(--tl-done); }
.tl-item.is-done .tl-badge { background: #eaf7ef; color: #15803d; }
.tl-item.is-active .tl-dot { background: var(--tl-active); animation: tl-pulse 1.4s ease-out infinite; }
.tl-item.is-active .tl-badge { background: #eaf2ff; color: #1d63c7; }
.tl-item.is-failed .tl-dot { background: var(--tl-failed); }
.tl-item.is-failed .tl-badge { background: #fdecec; color: #b91c1c; }
.tl-item.is-failed .tl-stage, .tl-item.is-failed .tl-msg { color: var(--tl-failed); }
.tl-item.is-warn .tl-dot { background: #f59e0b; }
.tl-item.is-warn .tl-badge { background: #fff6e6; color: #b45309; }
.tl-item.is-skip .tl-dot { background: #cbd5e1; }
@keyframes tl-pulse {
  0% { box-shadow: 0 0 0 0 rgba(64, 158, 255, .55); }
  70% { box-shadow: 0 0 0 9px rgba(64, 158, 255, 0); }
  100% { box-shadow: 0 0 0 0 rgba(64, 158, 255, 0); }
}
@media (prefers-reduced-motion: reduce) {
  .tl-item.is-active .tl-dot { animation: none; }
}
</style>
