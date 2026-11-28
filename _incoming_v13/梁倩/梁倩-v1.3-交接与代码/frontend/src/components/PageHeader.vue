<template>
  <header class="page-header">
    <div class="page-header__main">
      <h2 class="page-header__title">{{ title }}</h2>
      <p v-if="subtitle || $slots.subtitle" class="page-header__subtitle">
        <slot name="subtitle">{{ subtitle }}</slot>
      </p>
    </div>
    <div v-if="$slots.actions" class="page-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup>
// 统一页头：标题 + 可选副标题 + 右侧操作区
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' }
})
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
  margin-bottom: var(--space-5);
}

.page-header__main {
  min-width: 0;
}

.page-header__title {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 600;
  line-height: 1.3;
  color: var(--color-text-primary);
}

.page-header__subtitle {
  margin: var(--space-2) 0 0;
  font-size: var(--font-size-base);
  line-height: 1.5;
  color: var(--color-text-secondary);
}

.page-header__actions {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex-shrink: 0;
}
</style>
