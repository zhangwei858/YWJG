<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="24" color="#1A73E8"><FirstAidKit /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      background-color="#001529"
      text-color="#b3c0d1"
      active-text-color="#fff"
      router
    >
      <template v-for="item in menus" :key="item.path">
        <el-menu-item :index="item.path" v-if="!item.meta.perm || auth.hasPerm(item.meta.perm as string)">
          <el-icon><component :is="item.meta.icon" /></el-icon>
          <template #title>{{ item.meta.title }}</template>
        </el-menu-item>
      </template>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)

// 从路由表派生菜单（隐藏 hidden:true 项）
const menus = computed(() => {
  const rootRoute = route.matched.find((r) => r.path === '/')
  if (!rootRoute?.children) return []
  return rootRoute.children
    .filter((c) => !c.meta?.hidden)
    .map((c) => ({
      path: c.path.startsWith('/') ? c.path : `/${c.path}`,
      meta: c.meta || {},
    }))
})
</script>

<style scoped>
.sidebar-wrapper {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.logo {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  background: #001529;
  border-bottom: 1px solid #1f2d3d;
}
.logo-text {
  white-space: nowrap;
}
.el-menu {
  border-right: none;
  flex: 1;
}
</style>
