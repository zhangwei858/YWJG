/**
 * 用户偏好状态（共享模块：侧边栏折叠等）
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUserStore = defineStore('user', () => {
  const sidebarCollapsed = ref<boolean>(localStorage.getItem('sidebar_collapsed') === 'true')

  function toggleSidebar(): void {
    sidebarCollapsed.value = !sidebarCollapsed.value
    localStorage.setItem('sidebar_collapsed', String(sidebarCollapsed.value))
  }

  return { sidebarCollapsed, toggleSidebar }
})
