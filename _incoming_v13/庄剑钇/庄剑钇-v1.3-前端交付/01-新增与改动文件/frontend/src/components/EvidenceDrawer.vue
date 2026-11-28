<template>
  <el-drawer
    v-model="open"
    direction="rtl"
    size="460px"
    :with-header="false"
    append-to-body
    class="ev-drawer"
  >
    <div class="ev-shell">
      <header class="ev-head">
        <div>
          <span class="ev-eyebrow">原文出处</span>
          <h2 class="ev-title">{{ headline }}</h2>
        </div>
        <button class="ev-close" type="button" aria-label="关闭出处抽屉" @click="close">×</button>
      </header>

      <p v-if="sourceFile" class="ev-source">{{ sourceFile }}</p>

      <!-- 加载态：引文先出现，原文随后补上，避免抽屉空白一下 -->
      <div v-if="state === 'loading'" class="ev-state" aria-live="polite">
        <blockquote v-if="quoteText" class="ev-quote ev-quote-quiet">{{ quoteText }}</blockquote>
        <div class="ev-skeleton"><i></i><i></i><i></i></div>
        <p class="ev-state-text">正在取回原文片段…</p>
      </div>

      <!-- 错误态：越权与不存在合并为一句，不暴露「有没有这条证据」 -->
      <div v-else-if="state === 'error'" class="ev-state" role="alert">
        <p class="ev-error-title">{{ errorTitle }}</p>
        <p class="ev-error-desc">{{ errorMessage }}</p>
        <el-button size="small" @click="load">重试</el-button>
      </div>

      <template v-else>
        <p v-if="isBroken" class="ev-warn" role="alert">
          <strong>这句话在原文里找不到</strong>
          可能是模型改写了表述，也可能这条引用本身站不住。下面是材料原文，请以原文为准。
        </p>

        <!-- 上下文：接口的 before / after 是相邻的两块原文，接在片段前后读才连得上 -->
        <section v-if="beforeText" class="ev-block">
          <h3>前一段</h3>
          <p class="ev-ctx">{{ beforeText }}</p>
          <p class="ev-ctx-cut" aria-hidden="true">⋯</p>
        </section>

        <section class="ev-block">
          <h3>原文片段</h3>
          <p class="ev-text">
            <template v-if="parts.hit !== null">
              <span>{{ parts.before }}</span><mark class="ev-mark">{{ parts.hit }}</mark><span>{{ parts.after }}</span>
            </template>
            <template v-else>{{ parts.before }}</template>
          </p>
          <p v-if="parts.level === 2" class="ev-note">引文与原文有标点或空格差异，已按语义匹配定位。</p>
        </section>

        <section v-if="afterText" class="ev-block">
          <p class="ev-ctx-cut" aria-hidden="true">⋯</p>
          <h3>后一段</h3>
          <p class="ev-ctx">{{ afterText }}</p>
        </section>

        <section v-if="quoteText" class="ev-block">
          <h3>模型引用的原句</h3>
          <blockquote class="ev-quote">{{ quoteText }}</blockquote>
        </section>

        <footer class="ev-foot">
          <span class="ev-key" :title="activeKey" :class="{ 'ev-key-empty': !activeKey }">
            {{ activeKey || '无证据编号' }}
          </span>
          <el-button size="small" text :disabled="!quoteText" @click="copyQuote">复制引文</el-button>
        </footer>
      </template>
    </div>
  </el-drawer>
</template>

<script setup>
/**
 * 出处抽屉（K3）。只读：不编辑原文、不回写任何会话状态。
 *
 * 接口契约 v1.3 §3.5（沈文驰 11.28 交付）：GET /api/chunks/{chunk_key}
 *   → { chunk_key, text, page_num, before, after, source_file }
 * 注意接口里 **没有 quote**：那句话是调用方手里那条 evidence 自带的，所以由 seed 传进来，
 * 接口只负责补原文、页码与前后各一块上下文（契约 §3.5 的 before / after）。
 *
 * 服务端鉴权三步走，越权返回 404 而不是 403（防枚举），所以 404 与 403 用同一套文案。
 *
 * 两种用法：
 *   1. 全局（三处入口）：App.vue 里挂一个，页面调 openEvidence(ev)；
 *   2. 受控（自测页 /dev/zjy）：v-model + chunk-key + seed。
 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/utils/http'
import { evidenceBus } from '@/utils/evidenceBus'
import { splitByQuote } from '@/utils/quoteLocate'
import { fetchMockChunk, isMockChunkKey } from '@/utils/evidenceMock'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  chunkKey: { type: String, default: '' },
  // 调用方手里已有的 evidence：抽屉不等接口就能先显示引文与页码
  seed: { type: Object, default: null }
})
const emit = defineEmits(['update:modelValue'])

// 全局总线优先，其次才是受控 props
const activeKey = computed(() => (evidenceBus.open ? evidenceBus.key : props.chunkKey))
const activeSeed = computed(() => (evidenceBus.open ? evidenceBus.seed : props.seed))

const open = computed({
  get: () => evidenceBus.open || props.modelValue,
  set: (value) => {
    evidenceBus.open = value
    if (!value) emit('update:modelValue', false)
  }
})

const state = ref('loading')
const chunk = ref(null)
const errorStatus = ref(0)
const errorMessage = ref('')
let requestId = 0

const sourceFile = computed(
  () => chunk.value?.source_file || activeSeed.value?.source_file || ''
)
const headline = computed(() => {
  const page = chunk.value?.page_num ?? activeSeed.value?.page_num
  const slide = chunk.value?.slide_index ?? activeSeed.value?.slide_index
  if (page) return `第 ${page} 页`
  if (slide) return `第 ${slide} 张幻灯片`
  return chunk.value?.chapter_title || activeSeed.value?.chapter_title || '原文出处'
})
// 演示数据里的 mock_quote 用来模拟「模型改写过的引文」，接口上线后自然不存在
const quoteText = computed(
  () => chunk.value?.mock_quote || chunk.value?.quote
    || activeSeed.value?.quote || activeSeed.value?.text || ''
)
const parts = computed(() => splitByQuote(chunk.value?.text || '', quoteText.value))
const beforeText = computed(() => chunk.value?.before || '')
const afterText = computed(() => chunk.value?.after || '')
const isBroken = computed(
  () => Boolean(chunk.value?.text) && parts.value.hit === null && Boolean(quoteText.value)
)
const errorTitle = computed(() => {
  if (errorStatus.value === 404 || errorStatus.value === 403) return '该出处不可访问'
  if (errorStatus.value === 400) return '缺少证据编号'
  return '原文加载失败'
})

async function load() {
  const key = activeKey.value
  chunk.value = null
  errorStatus.value = 0
  errorMessage.value = ''

  if (!key) {
    state.value = 'error'
    errorStatus.value = 400
    errorMessage.value = '这条引用没有带证据编号，无法定位到原文片段。'
    return
  }

  const current = ++requestId
  state.value = 'loading'
  try {
    const data = isMockChunkKey(key)
      ? await fetchMockChunk(key)
      : await http.get(`/chunks/${encodeURIComponent(key)}`)
    if (current !== requestId) return // 期间又打开了别的出处，丢弃旧响应
    chunk.value = data || {}
    state.value = 'ready'
  } catch (error) {
    if (current !== requestId) return
    errorStatus.value = error?.response?.status || 0
    if (errorStatus.value === 404 || errorStatus.value === 403) {
      errorMessage.value = '该证据不存在，或不属于当前账号上传的材料。'
    } else {
      errorMessage.value = error?.message || '网络异常，未能取回原文。'
    }
    state.value = 'error'
  }
}

function close() {
  open.value = false
}

async function copyQuote() {
  if (!quoteText.value) return
  try {
    await navigator.clipboard.writeText(quoteText.value)
    ElMessage.success('引文已复制')
  } catch {
    ElMessage.warning('当前浏览器不允许写入剪贴板')
  }
}

// 打开即取数；同一次打开只取一次（换条目会重新触发）
watch(
  () => [open.value, activeKey.value],
  ([visible]) => {
    if (visible) load()
  },
  { immediate: true }
)
</script>

<style scoped>
/* 设计令牌尚未在 style.css 落地（梁倩 11.26），这里先给变量兜一层默认值：
   等全局令牌上线，删掉 fallback 即可，组件不用改。 */
/* 变量必须声明在 .ev-shell 上：el-drawer 用 Teleport 挂到 body，
   它的根节点拿不到本组件的 data-v 作用域，写在 .ev-drawer 上一律不生效。 */
.ev-shell {
  --ev-text: var(--color-text, var(--cn-color-text, #1f2937));
  --ev-sub: var(--color-text-2, var(--cn-color-text-2, #6b7280));
  --ev-weak: var(--color-text-3, var(--cn-color-text-3, #9ca3af));
  --ev-line: var(--color-border, var(--cn-color-border, #e5e7eb));
  --ev-primary: var(--color-primary, var(--cn-color-primary, #409eff));
  --ev-mark: var(--color-mark, var(--cn-color-mark, #ffd666));
  --ev-danger: var(--color-danger, var(--cn-color-danger, #dc2626));
}
/* 同样原因：与 .el-drawer__body 的组合选择器必须走全局，否则匹配不到 */
:global(.ev-drawer .el-drawer__body) { padding: 0; }
.ev-shell { display: flex; flex-direction: column; min-height: 100%; padding: 26px 24px; box-sizing: border-box; }
.ev-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.ev-eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .08em; color: var(--ev-weak); }
.ev-title { margin: 6px 0 0; font-size: 22px; line-height: 1.35; color: var(--ev-text); }
.ev-close { border: 0; background: transparent; font-size: 26px; line-height: 1; color: var(--ev-weak); cursor: pointer; padding: 0 4px; border-radius: 6px; }
.ev-close:hover { color: var(--ev-text); background: rgba(0, 0, 0, .05); }
.ev-source { margin: 10px 0 0; font-size: 12px; color: var(--ev-sub); word-break: break-all; }
.ev-state { padding: 48px 0; text-align: center; }
.ev-state-text { margin: 14px 0 0; font-size: 13px; color: var(--ev-sub); }
.ev-error-title { margin: 0 0 8px; font-size: 15px; font-weight: 600; color: var(--ev-danger); }
.ev-error-desc { margin: 0 0 18px; font-size: 13px; line-height: 1.8; color: var(--ev-sub); }
.ev-skeleton { display: flex; flex-direction: column; gap: 10px; margin-top: 22px; }
.ev-skeleton i { display: block; height: 12px; border-radius: 6px; background: linear-gradient(90deg, #eef1f5 25%, #f7f9fc 37%, #eef1f5 63%); background-size: 400% 100%; animation: ev-shimmer 1.4s ease infinite; }
.ev-skeleton i:nth-child(2) { width: 92%; }
.ev-skeleton i:nth-child(3) { width: 64%; }
@keyframes ev-shimmer { 0% { background-position: 100% 50%; } 100% { background-position: 0 50%; } }
.ev-warn { margin: 20px 0 0; padding: 12px 14px; border-radius: 10px; border-left: 3px solid var(--ev-danger); background: #fef2f2; font-size: 13px; line-height: 1.75; color: #7f1d1d; }
.ev-warn strong { display: block; margin-bottom: 2px; }
.ev-block { margin-top: 26px; }
.ev-block h3 { margin: 0 0 10px; font-size: 12px; font-weight: 600; letter-spacing: .06em; color: var(--ev-weak); }
.ev-text { margin: 0; font-size: 15px; line-height: 2.05; color: var(--ev-text); white-space: pre-wrap; word-break: break-word; }
.ev-ctx { margin: 0; font-size: 13px; line-height: 1.9; color: var(--ev-sub); white-space: pre-wrap; word-break: break-word; }
.ev-ctx-cut { margin: 8px 0 0; text-align: center; letter-spacing: .3em; color: var(--ev-line); font-size: 13px; }
.ev-mark { background: var(--ev-mark); color: inherit; padding: 2px 3px; border-radius: 3px; box-shadow: inset 0 -2px 0 #f0a020; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.ev-note { margin: 10px 0 0; font-size: 12px; color: var(--ev-sub); }
.ev-quote { margin: 0; padding: 14px 16px; border-left: 3px solid var(--ev-primary); border-radius: 0 10px 10px 0; background: #f5f9ff; font-size: 14px; line-height: 1.85; color: #274261; white-space: pre-wrap; word-break: break-word; }
.ev-quote-quiet { margin-top: 24px; opacity: .55; }
.ev-foot { margin-top: auto; padding-top: 26px; display: flex; align-items: center; justify-content: space-between; gap: 10px; border-top: 1px solid var(--ev-line); }
.ev-key { font-family: Consolas, 'Courier New', monospace; font-size: 11px; color: var(--ev-weak); word-break: break-all; }
.ev-key-empty { color: var(--ev-danger); }
</style>
