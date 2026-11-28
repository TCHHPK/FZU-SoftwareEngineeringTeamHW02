<template>
  <div style="padding: 40px; max-width: 800px; margin: 0 auto;">
    <h2>{{ title }}</h2>
    <p style="color: #666;">整理通常需要 30~120 秒（课件越大越久），请不要关闭页面</p>

    <el-progress :percentage="percent" :status="progressStatus" style="margin-top: 24px;" />
    <p style="text-align: center; margin-top: 12px; color: #606266;">{{ stageText }}</p>

    <el-alert
      v-if="errorMessage"
      title="任务失败"
      :description="errorMessage"
      type="error"
      show-icon
      style="margin-top: 24px;"
    />

    <el-alert
      v-if="timeoutMessage"
      title="等待超时"
      :description="timeoutMessage"
      type="warning"
      show-icon
      style="margin-top: 24px;"
    />

    <!-- 执行轨迹：默认收起，展开时才拉接口；任务失败时自动展开，因为那时最需要看卡在哪 -->
    <div style="margin-top: 24px;">
      <el-button link type="primary" @click="toggleTrace">
        {{ traceOpen ? '收起执行轨迹' : '查看执行轨迹' }}
      </el-button>
    </div>
    <TraceTimeline
      v-if="traceOpen"
      :events="traceEvents"
      :loading="traceLoading"
      :error="traceError"
    />

    <div v-if="finished" style="margin-top: 24px; text-align: center;">
      <el-button @click="router.push('/upload')">重新上传</el-button>
      <el-button type="primary" @click="router.push('/sessions')">查看历史任务</el-button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '@/utils/http'
import TraceTimeline from '@/components/TraceTimeline.vue'

const route = useRoute()
const router = useRouter()

const percent = ref(0)
const stageText = ref('正在提交任务…')
const backendStatus = ref('pending')
const errorMessage = ref('')
const timeoutMessage = ref('')

// 执行轨迹（K5）：懒加载，读不到不影响主流程，进度条照常走
const traceOpen = ref(false)
const traceEvents = ref([])
const traceLoading = ref(false)
const traceError = ref('')
const traceTried = ref(false)

// 轮询间隔与上限：1.5 秒一次，最多等 6 分钟（再久多半是卡住了）
const POLL_INTERVAL = 1500
const MAX_WAIT_MS = 6 * 60 * 1000

let timer = null
let startedAt = 0
let stopped = false

const title = computed(() => {
  if (backendStatus.value === 'failed') return '整理失败'
  if (backendStatus.value === 'success' || backendStatus.value === 'partial') return '整理已完成'
  return '正在整理笔记…'
})

const progressStatus = computed(() => {
  if (backendStatus.value === 'failed') return 'exception'
  if (backendStatus.value === 'success' || backendStatus.value === 'partial') return 'success'
  return ''
})

const finished = computed(
  () => ['success', 'partial', 'failed'].includes(backendStatus.value) || !!timeoutMessage.value
)

async function tick() {
  if (stopped) return
  try {
    // 拦截器已剥掉外层包络，这里直接拿到 SessionOut
    const session = await http.get(`/sessions/${route.params.id}`)
    if (!session) return

    backendStatus.value = session.status || 'pending'
    percent.value = Number(session.progress || 0)
    stageText.value = session.stage_message || '处理中…'

    if (session.status === 'failed') {
      errorMessage.value = session.error_message || '未知错误，请到服务器日志查看详细原因'
      stop()
      // 失败时最需要知道卡在哪一阶段，自动把轨迹展开
      traceOpen.value = true
      loadTrace()
      return
    }

    if (session.status === 'success' || session.status === 'partial') {
      percent.value = 100
      stageText.value = session.status === 'partial'
        ? '整理完成（部分内容有告警，结果页会显示）'
        : '整理完成，正在打开结果…'
      stop()
      // 稍等一下让用户看到 100%，再跳到结果页。
      // 例外：从结果页点「查看执行轨迹」进来时带 ?trace=1，此时不能跳走，
      // 否则刚展开的轨迹会被 800ms 后的跳转吃掉（这是集成时发现的真问题）。
      if (route.query.trace === "1") {
        traceOpen.value = true
        loadTrace()
      } else {
        setTimeout(() => router.push(`/sessions/${route.params.id}/result`), 800)
      }
      return
    }

    if (Date.now() - startedAt > MAX_WAIT_MS) {
      timeoutMessage.value = '等待超过 6 分钟仍未完成。任务可能仍在后台运行，可以先到「历史任务」查看；'
        + '若长时间无进展，请检查服务器日志与模型密钥配置。'
      stop()
    }
  } catch (e) {
    // 单次请求失败（网络抖动、服务重启）不应中断整体等待，继续下一轮
    console.warn('轮询任务状态失败，稍后重试：', e)
    stageText.value = '状态获取失败，正在重试…'
  }
}

/**
 * 拉执行轨迹。接口 GET /sessions/{id}/trace 由陈瑀涵 11.29 交付，
 * 未上线时这里只是拿不到数据，进度条和 stage_message 照常工作。
 * traceTried 只让它尝试一次：避免用户在页面上反复点开时重复打接口。
 */
async function loadTrace() {
  if (traceLoading.value || traceTried.value) return
  traceLoading.value = true
  traceError.value = ''
  try {
    const data = await http.get(`/sessions/${route.params.id}/trace`)
    // 契约 v1.3 §3.6 的响应是 { items: [...] }，不是裸数组
    const list = Array.isArray(data) ? data : (data?.items || data?.events || [])
    traceEvents.value = Array.isArray(list) ? list : []
  } catch (error) {
    traceEvents.value = []
    traceError.value = error?.response?.status === 404
      ? '这条任务还没有阶段记录。'
      : '轨迹暂时读不到，上面的进度不受影响。'
  } finally {
    traceTried.value = true
    traceLoading.value = false
  }
}

function toggleTrace() {
  traceOpen.value = !traceOpen.value
  if (traceOpen.value) loadTrace()
}

function stop() {
  stopped = true
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

onMounted(() => {
  startedAt = Date.now()
  tick()
  timer = setInterval(tick, POLL_INTERVAL)
})

onUnmounted(stop)
</script>
