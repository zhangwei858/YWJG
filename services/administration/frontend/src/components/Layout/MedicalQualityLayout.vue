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
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useAuthStore } from '@/stores/auth'
import AppSidebar from './MedicalQualitySidebar.vue'
import AppHeader from './AppHeader.vue'

const route = useRoute()
const userStore = useUserStore()
const auth = useAuthStore()
const collapsed = computed(() => userStore.sidebarCollapsed)

onMounted(async () => {
  await auth.fetchCurrentUser()
})
</script>

<style scoped>
.app-layout { height: 100vh; }
.app-sidebar {
  background: transparent;
  transition: width 0.2s;
  overflow: hidden;
  border-right: none;
}
.app-header {
  background: #fff;
  border-bottom: 1px solid #f1f5f9;
  box-shadow: 0 1px 3px rgba(30,41,59,0.03);
  padding: 0 var(--spacing-lg);
  display: flex;
  align-items: center;
}
.app-main {
  background: var(--bg-page);
  padding: var(--spacing-lg);
  overflow-y: auto;
}
.fade-enter-active, .fade-leave-active { transition: opacity 0.15s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
