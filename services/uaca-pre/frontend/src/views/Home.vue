<template>
  <div class="home-card" v-loading="redirecting">
    <!-- 有任意可访问菜单：自动跳到第一个有权访问的页面 -->
    <!-- 无任何可访问权限：停留本页给出 403 提示（UACA-013：禁止跳回受守卫保护的 '/' 形成死循环） -->
    <el-result
      v-if="!redirecting"
      icon="warning"
      title="403"
      sub-title="抱歉，您没有访问当前系统任何功能的权限，请联系管理员分配权限"
    >
      <template #extra>
        <el-button @click="reloadSelf">重新加载</el-button>
      </template>
    </el-result>
  </div>
</template>

<script setup lang="ts">
/**
 * 工作台（/）——守卫失败时被重定向到这里（UACA-013 修复终点）：
 * 1. 按侧栏菜单顺序找到第一个有权访问的路由并自动跳转；
 * 2. 一个权限都没有：本页为 public 路由，直接展示"无权限"结果页，不再循环重定向。
 */
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const redirecting = ref(true)

const MENU_CANDIDATES: Array<{ path: string; perm: string }> = [
  { path: '/users', perm: 'system:user:manage' },
  { path: '/roles', perm: 'system:role:manage' },
  { path: '/dicts', perm: 'system:dict:read' },
  { path: '/system-config', perm: 'system:config:read' },
  { path: '/audit-logs', perm: 'system:audit:read' },
]

onMounted(async () => {
  // 用户信息可能尚未加载（守卫已保证登录，但 me 可能刚回来）
  if (!auth.user) {
    await auth.fetchCurrentUser().catch(() => undefined)
  }
  const target = MENU_CANDIDATES.find((m) => auth.hasPerm(m.perm))
  redirecting.value = false
  if (target && router.currentRoute.value.path !== target.path) {
    router.replace(target.path).catch(() => undefined)
  }
})

function reloadSelf() {
  window.location.reload()
}
</script>

<style scoped>
.home-card {
  min-height: 200px;
}
</style>
