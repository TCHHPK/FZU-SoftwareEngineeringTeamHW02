<template>
  <el-container class="app-layout">
    <!-- 左侧菜单栏 -->
    <el-aside width="200px" class="app-aside">
      <div class="app-brand">课程笔记 Agent</div>

      <el-menu router :default-active="$route.path" class="app-menu">
        <el-menu-item v-if="features.upload !== false" index="/upload">上传课件</el-menu-item>
        <el-menu-item v-if="features.sessions !== false" index="/sessions">历史任务</el-menu-item>
        <el-menu-item v-if="features.self_test !== false" index="/self-tests">智能自测</el-menu-item>
        <el-menu-item v-if="features.wrong_book !== false" index="/wrong-book">错题本</el-menu-item>
        <el-menu-item v-if="features.chat !== false" index="/chat">问答</el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 右侧内容区 -->
    <el-container class="app-body">
      <el-header class="app-header">
        <el-button link @click="handleLogout">退出登录</el-button>
      </el-header>

      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import http from '@/utils/http'
import { ElMessage } from 'element-plus'

const router = useRouter()
const features = ref({})

onMounted(async () => {
  try {
    const res = await http.get('/meta')
    features.value = res?.features || {}
  } catch (e) {
    // 读取失败时默认全部显示，避免菜单缺失
    features.value = { chat: true, sessions: true, upload: true, self_test: true, wrong_book: true }
  }
})

async function handleLogout() {
  try {
    await http.post('/auth/logout')
  } catch (e) {
    // 忽略后端报错，强制前端退出
  }
  localStorage.removeItem('token')
  ElMessage.success('已退出登录')
  router.push('/login')
}
</script>

<style scoped>
.app-layout {
  height: 100vh;
}

/* 左侧菜单栏：毛玻璃 + 令牌 */
.app-aside {
  display: flex;
  flex-direction: column;
  background: var(--color-bg-glass);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-right: 1px solid var(--color-bg-glass-strong);
}

.app-brand {
  padding: var(--space-5);
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
}

.app-menu {
  flex: 1;
  background: transparent;
  border-right: none;
}

.app-body {
  background: transparent;
}

/* 顶部栏 */
.app-header {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  border-bottom: 1px solid var(--color-border-light);
  background: var(--color-bg-glass);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}

/* 内容区 */
.app-main {
  padding: var(--space-6);
  overflow: auto;
}
</style>
