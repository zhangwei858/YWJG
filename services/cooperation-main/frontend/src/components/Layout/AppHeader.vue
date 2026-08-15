<template>
  <div class="header">
    <div class="header-left">
      <button class="collapse-btn" @click="userStore.toggleSidebar()" aria-label="折叠侧边栏">
        <svg v-if="!collapsed" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="20" height="20">
          <line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="15" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="20" height="20">
          <line x1="21" y1="6" x2="3" y2="6"/><line x1="15" y1="12" x2="3" y2="12"/><line x1="21" y1="18" x2="3" y2="18"/>
        </svg>
      </button>
      <el-breadcrumb separator="/" class="breadcrumb" v-if="!collapsed">
        <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
        <el-breadcrumb-item v-if="currentTitle">{{ currentTitle }}</el-breadcrumb-item>
      </el-breadcrumb>
    </div>

    <div class="header-right">
      <!-- 快捷通知入口 -->
      <button class="header-btn" aria-label="通知" @click="handleNotification">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="18" height="18">
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>
        </svg>
        <span v-if="alertCount > 0" class="notif-dot"></span>
      </button>

      <!-- 分隔线 -->
      <div class="header-divider"></div>

      <!-- 用户下拉 -->
      <el-dropdown trigger="click" @command="handleCommand">
        <span class="user-trigger" tabindex="0">
          <div class="user-avatar">{{ user?.real_name?.[0] || 'U' }}</div>
          <div class="user-meta">
            <span class="user-name">{{ user?.real_name || '用户' }}</span>
            <span class="user-role">{{ user?.role_name || '' }}</span>
          </div>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="14" height="14" class="chevron">
            <polyline points="6 9 12 15 18 9"/>
          </svg>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="logout">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16" style="margin-right:6px">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
              </svg>
              退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()

const user = computed(() => auth.user)
const collapsed = computed(() => userStore.sidebarCollapsed)
const currentTitle = computed(() => (route.meta.title as string) || '')

// 通知数从后端获取（暂未实现，显示 0）
const alertCount = ref(0)

function handleNotification() {
  ElMessage.info('通知中心开发中')
}

async function handleCommand(command: string) {
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm('确定退出登录吗？', '提示', { type: 'warning', confirmButtonText: '退出', cancelButtonText: '取消' })
      await auth.logout()
      ElMessage.success('已安全退出')
      router.push('/login')
    } catch {}
  }
}
</script>

<style scoped>
.header {
  height: var(--header-height);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 var(--spacing-lg);
  background: var(--bg-card);
  border-bottom: 1px solid var(--border-color);
  box-shadow: 0 1px 3px rgba(15,23,42,.04);
  flex-shrink: 0;
  position: relative; z-index: 50;
}

/* ===== 左侧 ===== */
.header-left {
  display: flex; align-items: center; gap: 12px; min-width: 0;
}

.collapse-btn {
  width: 32px; height: 32px;
  display: flex; align-items: center; justify-content: center;
  border: 1px solid var(--border-color); border-radius: var(--radius-sm);
  background: var(--bg-card); color: var(--text-secondary);
  cursor: pointer; flex-shrink: 0;
  transition: all .15s;
}
.collapse-btn:hover { color: var(--primary); border-color: var(--primary-border); background: var(--primary-faint); }

.breadcrumb { font-size: 13px; color: var(--text-muted); }
.breadcrumb :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) { color: var(--text-primary); font-weight: 500; }

/* ===== 右侧 ===== */
.header-right { display: flex; align-items: center; gap: 8px; }

.header-btn {
  position: relative;
  width: 36px; height: 36px;
  display: flex; align-items: center; justify-content: center;
  border: none; border-radius: var(--radius-sm);
  background: transparent; color: var(--text-secondary);
  cursor: pointer; transition: all .15s;
}
.header-btn:hover { background: var(--bg-active); color: var(--primary); }
.notif-dot {
  position: absolute; top: 6px; right: 6px;
  width: 7px; height: 7px; border-radius: 50%;
  background: var(--danger); border: 1.5px solid var(--bg-card);
}

.header-divider { width: 1px; height: 24px; background: var(--border-color); }

/* ===== 用户触发区 ===== */
.user-trigger {
  display: flex; align-items: center; gap: 8px;
  padding: 4px 6px 4px 4px;
  border-radius: var(--radius-md);
  cursor: pointer; transition: background .15s;
}
.user-trigger:hover, .user-trigger:focus-visible { background: var(--bg-active); }
.user-trigger:focus-visible { outline: 2px solid var(--primary); outline-offset: 1px; }

.user-avatar {
  width: 32px; height: 32px; border-radius: 8px;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  color: #fff; font-size: 13px; font-weight: 600;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.user-meta { display: flex; flex-direction: column; line-height: 1.2; }
.user-name { font-size: 13px; font-weight: 600; color: var(--text-primary); }
.user-role { font-size: 11px; color: var(--text-muted); }
.chevron { color: var(--text-muted); transition: transform .15s; }
.user-trigger:hover .chevron { color: var(--primary); }
</style>
