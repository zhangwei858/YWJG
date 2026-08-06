<template>
  <div class="header-wrapper flex-between">
    <div class="header-left flex">
      <el-icon class="collapse-btn" @click="userStore.toggleSidebar()">
        <Fold v-if="!userStore.sidebarCollapsed" />
        <Expand v-else />
      </el-icon>
      <el-breadcrumb separator="/" class="ml-md">
        <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
        <el-breadcrumb-item v-if="currentTitle">{{ currentTitle }}</el-breadcrumb-item>
      </el-breadcrumb>
    </div>
    <div class="header-right flex" style="gap: 12px; align-items: center;">
      <el-tag size="small" type="info">{{ auth.user?.role_name }}</el-tag>
      <el-dropdown @command="handleCommand">
        <span class="user-info flex" style="align-items: center; gap: 8px; cursor: pointer;">
          <el-avatar :size="28" icon="UserFilled" />
          <span>{{ auth.user?.real_name }}</span>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="profile">个人信息</el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()

const currentTitle = computed(() => (route.meta.title as string) || '')

async function handleCommand(command: string) {
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm('确定退出登录吗？', '提示', { type: 'warning' })
      await auth.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
    } catch {
      // 取消
    }
  } else if (command === 'profile') {
    ElMessage.info('个人信息页面待开发')
  }
}
</script>

<style scoped>
.collapse-btn {
  font-size: 20px;
  cursor: pointer;
  color: var(--text-secondary);
}
.collapse-btn:hover {
  color: var(--primary);
}
</style>
