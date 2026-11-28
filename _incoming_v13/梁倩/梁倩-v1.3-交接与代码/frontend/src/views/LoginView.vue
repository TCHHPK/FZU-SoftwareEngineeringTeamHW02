<template>
  <div class="login-page">
    <h1 class="login-title">大学生课程课件笔记整理与知识梳理 Agent</h1>
    <el-card class="login-card">
      <h2 class="login-card__title">登录系统</h2>

      <el-form :model="form" @submit.prevent="handleLogin">
        <el-form-item>
          <el-input v-model="form.username" placeholder="请输入账号" size="large" />
        </el-form-item>
        <el-form-item>
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            show-password
            size="large"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-button
          type="primary"
          native-type="submit"
          size="large"
          class="login-submit"
          :loading="loading"
        >
          登录
        </el-button>
      </el-form>

      <div class="login-card__footer">
        <span>没有账号？</span>
        <el-link type="primary" @click="$router.push('/register')">去注册</el-link>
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

async function handleLogin() {
  if (!form.username || !form.password) return ElMessage.warning('请输入账号和密码')

  loading.value = true
  try {
    const res = await http.post('/auth/login', form)

    ElMessage.success('登录成功！')
    if (res.token) localStorage.setItem('token', res.token)
    router.push('/upload')
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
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

/* 大标题 */
.login-title {
  color: var(--color-text-primary);
  text-align: center;
  letter-spacing: 2px;
  text-shadow: var(--shadow-sm);
  margin-bottom: var(--space-8);
  font-size: var(--font-size-title);
  font-weight: 700;
}

/* 玻璃卡片 */
.login-card {
  backdrop-filter: blur(15px);
  -webkit-backdrop-filter: blur(15px);
  border: 1px solid var(--color-bg-glass-strong);
  border-radius: var(--radius-md);
  width: 400px;
  max-width: 100%;
  box-shadow: var(--shadow-lg);
  background: var(--color-bg-glass);
}

.login-card__title {
  text-align: center;
  margin-bottom: var(--space-6);
  font-size: var(--font-size-xl);
  color: var(--color-text-primary);
  font-weight: 600;
}

.login-submit {
  width: 100%;
}

.login-card__footer {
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
