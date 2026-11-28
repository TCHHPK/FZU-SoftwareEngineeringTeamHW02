<template>
  <router-view />
  <!--
    出处抽屉全局只挂这一个实例。
    结果页 / 自测页 / 错题页的页码标签点开，都调 utils/evidenceBus 的 openEvidence(ev)，
    页面里不需要各自维护 visible / chunkKey / seed 三个状态，也不用各改一次状态逻辑。
  -->
  <EvidenceDrawer />

  <!-- 演示向导：任意页面按 Shift + D 唤起，演示时用来提示"下一步该点哪" -->
  <DemoGuide v-model="guideOpen" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import EvidenceDrawer from '@/components/EvidenceDrawer.vue'
import DemoGuide from '@/components/DemoGuide.vue'

const guideOpen = ref(false)

function onKeydown(event) {
  // Shift + D；输入框里打字时不拦截
  const tag = (event.target?.tagName || '').toLowerCase()
  if (tag === 'input' || tag === 'textarea' || event.target?.isContentEditable) return
  if (event.shiftKey && (event.key === 'D' || event.key === 'd')) {
    event.preventDefault()
    guideOpen.value = !guideOpen.value
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style>
/* 三处入口共用的可点样式：页面里只加 class="evidence-trigger"，不用各写一遍 cursor */
.evidence-trigger { cursor: pointer; }
.evidence-trigger:focus-visible { outline: 2px solid var(--color-primary, var(--cn-color-primary, #409eff)); outline-offset: 2px; }
</style>
