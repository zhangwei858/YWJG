<template>
  <div class="sidebar">
    <!-- Logo 区域 -->
    <div class="sidebar-logo" :class="{ collapsed }">
      <div class="logo-mark">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/>
          <path d="m12 15-3-3a2.18 2.18 0 0 1 0-3.09 2.44 2.44 0 0 1 3.09 0l3 3a2.18 2.18 0 0 1 0 3.09 2.44 2.44 0 0 1-3.09 0z"/>
          <circle cx="20" cy="4" r="2"/>
        </svg>
      </div>
      <span v-show="!collapsed" class="logo-text">医务监管</span>
    </div>

    <!-- 导航菜单 -->
    <nav class="sidebar-nav" role="navigation" aria-label="主导航">
      <div class="nav-section-label" v-show="!collapsed">主菜单</div>
      <ul class="nav-list">
        <li v-for="item in navItems" :key="item.path">
          <router-link
            :to="item.path"
            class="nav-item"
            :class="{ active: isActive(item.path) }"
            :aria-current="isActive(item.path) ? 'page' : undefined"
          >
            <span class="nav-icon" aria-hidden="true">
              <svg v-if="item.icon === 'dashboard'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/>
                <rect width="7" height="7" x="3" y="14" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/>
              </svg>
              <svg v-else-if="item.icon === 'users'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
                <path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
              </svg>
              <svg v-else-if="item.icon === 'alert'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
              </svg>
            </span>
            <span v-show="!collapsed" class="nav-label">{{ item.label }}</span>
            <span v-if="item.badge && !collapsed" class="nav-badge">{{ item.badge }}</span>
          </router-link>
        </li>
      </ul>
    </nav>

    <!-- 底部用户信息 -->
    <div v-show="!collapsed" class="sidebar-footer">
      <div class="footer-user">
        <div class="footer-avatar">{{ user?.real_name?.[0] || 'U' }}</div>
        <div class="footer-info">
          <div class="footer-name">{{ user?.real_name || '用户' }}</div>
          <div class="footer-role">{{ user?.role_name || '' }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const auth = useAuthStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
const user = computed(() => auth.user)

const navItems = [
  { path: '/leader-dashboard', label: '工作台', icon: 'dashboard' },
  { path: '/physicians', label: '医师管理', icon: 'users' },
  { path: '/incidents', label: '不良事件', icon: 'alert', badge: 3 },
]

function isActive(path: string): boolean {
  return route.path === path || route.path.startsWith(path + '/')
}
</script>

<style scoped>
.sidebar {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, var(--sidebar-bg-start) 0%, var(--sidebar-bg-end) 100%);
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
}

/* 顶部光晕装饰 */
.sidebar::before {
  content: '';
  position: absolute;
  top: -30%; left: -20%;
  width: 140%; height: 60%;
  background: radial-gradient(ellipse, rgba(59,130,246,.12) 0%, transparent 70%);
  pointer-events: none;
}

/* ===== Logo ===== */
.sidebar-logo {
  height: var(--header-height);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  border-bottom: 1px solid rgba(96,165,250,.10);
  flex-shrink: 0;
  padding: 0 12px;
  transition: justify-content .2s;
}
.sidebar-logo.collapsed { justify-content: center; }

.logo-mark {
  width: 32px; height: 32px;
  border-radius: 8px;
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
  display: flex; align-items: center; justify-content: center;
  color: #fff; flex-shrink: 0;
}
.logo-mark svg { width: 18px; height: 18px; }

.logo-text {
  font-size: 15px; font-weight: 700; color: #fff;
  letter-spacing: .3px; white-space: nowrap;
}

/* ===== 导航 ===== */
.sidebar-nav { flex: 1; overflow-y: auto; padding: 8px 0; }

.nav-section-label {
  font-size: 10px; font-weight: 600; color: var(--sidebar-text-muted);
  text-transform: uppercase; letter-spacing: .08em;
  padding: 12px 16px 6px; white-space: nowrap;
}

.nav-list { list-style: none; margin: 0; padding: 0; }

.nav-item {
  display: flex; align-items: center; gap: 10px;
  padding: 9px 12px; margin: 2px 8px;
  border-radius: 0 8px 8px 0;
  font-size: 13.5px; font-weight: 500;
  color: var(--sidebar-text-muted);
  text-decoration: none;
  transition: background .15s, color .15s;
  position: relative; cursor: pointer;
}
.nav-item:hover {
  background: rgba(59,130,246,.08);
  color: var(--sidebar-text-active);
}
.nav-item.active {
  background: linear-gradient(90deg, rgba(59,130,246,.22), rgba(59,130,246,.04));
  color: #fff; font-weight: 600;
}
.nav-item.active::before {
  content: '';
  position: absolute; left: 0; top: 50%; transform: translateY(-50%);
  width: 3px; height: 20px; border-radius: 0 2px 2px 0;
  background: var(--sidebar-accent);
}
.nav-icon {
  width: 18px; height: 18px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
}
.nav-icon svg { width: 100%; height: 100%; }
.nav-label { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nav-badge {
  font-size: 10px; font-weight: 600;
  padding: 1px 6px; border-radius: 99px;
  background: rgba(239,68,68,.2); color: #fca5a5;
}

/* ===== Footer ===== */
.sidebar-footer {
  padding: 12px; border-top: 1px solid rgba(96,165,250,.10);
  flex-shrink: 0;
}
.footer-user {
  display: flex; align-items: center; gap: 10px;
  padding: 6px 4px;
}
.footer-avatar {
  width: 32px; height: 32px; border-radius: 8px;
  background: linear-gradient(135deg, #3b82f6, #60a5fa);
  color: #fff; font-size: 13px; font-weight: 600;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.footer-info { min-width: 0; }
.footer-name { font-size: 13px; font-weight: 600; color: #e0e7ff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.footer-role { font-size: 11px; color: var(--sidebar-text-muted); margin-top: 1px; }

/* ===== Element Plus 覆盖 ===== */
:deep(.el-menu) { background: transparent !important; border: none !important; }
</style>
