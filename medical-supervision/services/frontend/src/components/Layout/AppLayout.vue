<template>
  <el-container class="app-layout">
    <el-aside :width="collapsed ? '64px' : '220px'" class="app-sidebar">
      <AppSidebar />
    </el-aside>
    <el-container>
      <el-header class="app-header" height="56px">
        <AppHeader />
      </el-header>
      <el-main class="app-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useUserStore } from '@/stores/user'
import AppSidebar from './AppSidebar.vue'
import AppHeader from './AppHeader.vue'

const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
</script>

<style scoped>
.app-layout {
  height: 100vh;
}
.app-sidebar {
  background: #001529;
  transition: width 0.2s;
  overflow: hidden;
}
.app-header {
  background: #fff;
  border-bottom: 1px solid var(--border-color);
  padding: 0 var(--spacing-lg);
  display: flex;
  align-items: center;
}
.app-main {
  background: var(--bg-page);
  padding: var(--spacing-lg);
  overflow-y: auto;
}
.fade-enter-active, .fade-leave-active {
  transition: opacity 0.15s;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}
</style>
