<template>
  <div class="empty-state">
    <!-- 加载态 -->
    <template v-if="state === 'loading'">
      <el-icon class="empty-state__icon is-loading" :size="40"><Loading /></el-icon>
      <p class="empty-state__text">{{ text || '加载中…' }}</p>
    </template>

    <!-- 错误态 -->
    <template v-else-if="state === 'error'">
      <el-icon class="empty-state__icon is-error" :size="40"><WarningFilled /></el-icon>
      <p class="empty-state__text">{{ text || '加载失败，请稍后重试' }}</p>
      <div v-if="$slots.default" class="empty-state__actions">
        <slot />
      </div>
    </template>

    <!-- 空态（默认） -->
    <template v-else>
      <el-icon class="empty-state__icon" :size="40"><FolderOpened /></el-icon>
      <p class="empty-state__text">{{ text || '暂无数据' }}</p>
      <div v-if="$slots.default" class="empty-state__actions">
        <slot />
      </div>
    </template>
  </div>
</template>

<script setup>
import { Loading, WarningFilled, FolderOpened } from '@element-plus/icons-vue'

// 统一三态组件：empty（默认）/ loading / error
defineProps({
  state: { type: String, default: 'empty' },
  text: { type: String, default: '' }
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-10) var(--space-6);
  text-align: center;
}

.empty-state__icon {
  color: var(--color-text-placeholder);
}

.empty-state__icon.is-error {
  color: var(--color-danger);
}

.empty-state__icon.is-loading {
  color: var(--color-primary);
  animation: empty-state-spin 1.2s linear infinite;
}

.empty-state__text {
  margin: var(--space-4) 0 0;
  font-size: var(--font-size-base);
  line-height: 1.6;
  color: var(--color-text-secondary);
}

.empty-state__actions {
  margin-top: var(--space-5);
  display: flex;
  gap: var(--space-3);
}

@keyframes empty-state-spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
</style>
