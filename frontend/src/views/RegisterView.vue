<template>
  <div class="register-page">
    <el-card class="register-card">
      <h2 class="register-card__title">注册账号</h2>

      <el-form :model="form" @submit.prevent="handleRegister">
        <el-form-item>
          <el-input v-model="form.username" placeholder="请输入用户名" size="large" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="请输入密码" show-password size="large" />
        </el-form-item>
        <el-button type="primary" native-type="submit" size="large" class="register-submit" :loading="loading">
          注册
        </el-button>
      </el-form>

      <div class="register-card__footer">
        <span>已有账号？</span>
        <el-link type="primary" @click="$router.push('/login')">去登录</el-link>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/utils/http'

const router = useRouter()
const loading = ref(false)
const form = reactive({ username: '', password: '' })

async function handleRegister() {
  if (!form.username || !form.password) return ElMessage.warning('请输入账号和密码')

  loading.value = true
  try {
    await http.post('/auth/register', form)

    ElMessage.success('注册成功，请登录！')
    router.push('/login')
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.register-page {
  width: 100vw;
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  padding: var(--space-6);
  box-sizing: border-box;
  background-image: url('@/assets/login-bg.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  background-color: var(--color-bg-page);
  position: relative;
  overflow: hidden;
}

/* 玻璃卡片 */
.register-card {
  backdrop-filter: blur(15px);
  -webkit-backdrop-filter: blur(15px);
  border: 1px solid var(--color-bg-glass-strong);
  border-radius: var(--radius-md);
  width: 400px;
  max-width: 100%;
  box-shadow: var(--shadow-lg);
  background: var(--color-bg-glass);
}

.register-card__title {
  text-align: center;
  margin-bottom: var(--space-6);
  font-size: var(--font-size-xl);
  color: var(--color-text-primary);
  font-weight: 600;
}

.register-submit {
  width: 100%;
}

.register-card__footer {
  text-align: center;
  margin-top: var(--space-4);
  font-size: var(--font-size-base);
  color: var(--color-text-regular);
}

/* 输入框 */
:deep(.el-input__wrapper) {
  background: var(--color-bg-elevated);
  box-shadow: inset 0 0 0 1px var(--color-border-light);
}
:deep(.el-input__wrapper.is-focus) {
  box-shadow: inset 0 0 0 1px var(--color-primary);
}
:deep(.el-input__inner) {
  color: var(--color-text-primary);
  background: transparent;
}
</style>
