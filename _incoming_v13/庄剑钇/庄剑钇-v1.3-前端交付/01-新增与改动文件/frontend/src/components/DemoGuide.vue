<template>
  <div v-if="modelValue" class="dg" :class="{ 'is-collapsed': collapsed }" role="complementary" aria-label="演示向导">
    <button v-if="collapsed" class="dg-fab" type="button" @click="collapsed = false">
      演示 {{ index + 1 }}/{{ activeSteps.length }}
    </button>

    <template v-else>
      <header class="dg-head">
        <span class="dg-progress">第 {{ index + 1 }} / {{ activeSteps.length }} 步</span>
        <span class="dg-actions">
          <button type="button" title="收起（不结束演示）" @click="collapsed = true">—</button>
          <button type="button" title="结束演示" @click="close">×</button>
        </span>
      </header>

      <h4 class="dg-title">{{ current.title }}</h4>
      <p class="dg-hint">{{ current.hint }}</p>
      <p v-if="current.expect" class="dg-expect"><span>过关标准</span>{{ current.expect }}</p>

      <div class="dg-dots" role="tablist">
        <button
          v-for="(step, i) in activeSteps"
          :key="step.title"
          type="button"
          role="tab"
          :aria-selected="i === index"
          :aria-label="`跳到第 ${i + 1} 步：${step.title}`"
          :class="{ active: i === index, done: i < index }"
          @click="index = i"
        ></button>
      </div>

      <footer class="dg-foot">
        <el-button size="small" :disabled="index === 0" @click="prev">上一步</el-button>
        <el-button size="small" type="primary" @click="next">
          {{ index === activeSteps.length - 1 ? '完成' : '下一步' }}
        </el-button>
      </footer>
      <p class="dg-tip">← → 切换，Esc 结束</p>
    </template>
  </div>
</template>

<script setup>
/**
 * 演示向导（12.01）。纯前端浮层，不调用任何接口。
 *
 * 定位在左下角：出处抽屉从右侧滑出占 460px，浮层放右边会互相遮挡。
 *
 * 下面五步是按「五路径走查」的骨架写的，最终文案以王可人的 PPT 演示稿
 * 和张佩琪的走查表为准 —— 调用方通过 steps 传入即可整体替换，组件不写死内容。
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

const DEFAULT_STEPS = [
  {
    title: '讲清一句话的出处',
    hint: '在结果页任一知识点后面点「第 14 页」这类角标，抽屉会从右侧滑出。',
    expect: '抽屉里同时看到原文、高亮的那一句、页码和文件名。'
  },
  {
    title: '笔记是不是能直接用来复习',
    hint: '切到「结构化笔记」，按章节从上往下过一遍。',
    expect: '每条知识点都挂着出处角标，没有一条是「无出处」。'
  },
  {
    title: '自测到错题的闭环',
    hint: '进入智能自测 → 交卷 → 看批改结果 → 打开错题本。',
    expect: '刚做错的题出现在错题本里，不用手动添加。'
  },
  {
    title: '从知识点跳到图上那个节点',
    hint: '在结果页点「打开图形化思维导图」，再从右侧详情点定位。',
    expect: '目标节点被高亮并居中，不用自己在画布上找。'
  },
  {
    title: '过程也能被看见',
    hint: '回到进度页，看下面那条执行轨迹。',
    expect: '阶段名和数量都来自后端，失败的那一段是红色的。'
  }
]

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  // 传空数组时用下面内置的默认脚本（defineProps 里不能直接引用本地常量，故这里给 []）
  steps: { type: Array, default: () => [] }
})
const emit = defineEmits(['update:modelValue'])

const index = ref(0)
const collapsed = ref(false)
const activeSteps = computed(() => (props.steps?.length ? props.steps : DEFAULT_STEPS))
const current = computed(() => activeSteps.value[index.value] || {})

function close() {
  emit('update:modelValue', false)
}
function prev() {
  index.value = Math.max(0, index.value - 1)
}
function next() {
  if (index.value >= activeSteps.value.length - 1) {
    close()
    return
  }
  index.value += 1
}

function onKeydown(event) {
  if (!props.modelValue) return
  // 用户正在输入时不抢键盘
  const tag = event.target?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || event.target?.isContentEditable) return
  if (event.key === 'ArrowRight') { next(); event.preventDefault() }
  else if (event.key === 'ArrowLeft') { prev(); event.preventDefault() }
  else if (event.key === 'Escape' && !collapsed.value) { close() }
}

watch(() => props.modelValue, (visible) => {
  if (visible) index.value = 0
})

onMounted(() => window.addEventListener('keydown', onKeydown))
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.dg {
  --dg-text: var(--color-text, var(--cn-color-text, #1f2937));
  --dg-sub: var(--color-text-2, var(--cn-color-text-2, #5b6675));
  --dg-weak: var(--color-text-3, var(--cn-color-text-3, #97a1ae));
  position: fixed;
  left: 24px;
  bottom: 24px;
  z-index: 2500;
  width: 328px;
  box-sizing: border-box;
  padding: 16px 18px 12px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, .7);
  background: rgba(255, 255, 255, .82);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  box-shadow: 0 12px 36px rgba(24, 39, 75, .16);
  color: var(--dg-text);
}
.dg.is-collapsed { width: auto; padding: 0; border: 0; background: transparent; box-shadow: none; }
.dg-fab { border: 0; cursor: pointer; padding: 9px 15px; border-radius: 999px; background: #409eff; color: #fff; font-size: 12px; font-weight: 600; box-shadow: 0 8px 20px rgba(64, 158, 255, .36); }
.dg-fab:hover { filter: brightness(1.06); }
.dg-head { display: flex; align-items: center; justify-content: space-between; }
.dg-progress { font-size: 11px; font-weight: 600; letter-spacing: .06em; color: var(--dg-weak); }
.dg-actions { display: flex; gap: 2px; }
.dg-actions button { border: 0; background: transparent; cursor: pointer; width: 22px; height: 22px; border-radius: 6px; color: var(--dg-weak); font-size: 15px; line-height: 1; }
.dg-actions button:hover { background: rgba(0, 0, 0, .06); color: var(--dg-text); }
.dg-title { margin: 8px 0 6px; font-size: 15px; font-weight: 700; line-height: 1.45; }
.dg-hint { margin: 0; font-size: 13px; line-height: 1.8; color: var(--dg-sub); }
.dg-expect { margin: 10px 0 0; padding: 8px 10px; border-radius: 9px; background: #f2f8ff; font-size: 12px; line-height: 1.7; color: #1d4f8f; }
.dg-expect span { display: block; margin-bottom: 1px; font-size: 11px; font-weight: 600; color: #4b7fc0; }
.dg-dots { display: flex; gap: 6px; margin: 14px 0 0; }
.dg-dots button { width: 22px; height: 4px; padding: 0; border: 0; border-radius: 999px; background: #dfe5ec; cursor: pointer; transition: background .2s ease, width .2s ease; }
.dg-dots button.done { background: #a8c8ef; }
.dg-dots button.active { width: 30px; background: #409eff; }
.dg-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.dg-tip { margin: 8px 0 0; text-align: right; font-size: 11px; color: var(--dg-weak); }
@media (max-width: 720px) {
  .dg { left: 12px; right: 12px; bottom: 12px; width: auto; }
}
</style>
