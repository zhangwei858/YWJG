/**
 * uaca-pre 路由配置（用户权限管理）
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('@/components/Layout/AppLayout.vue'),
    /**
     * UACA-013 修复：'/' 不再 redirect 到受权限守卫保护的 '/users'。
     * 守卫对无权限用户 next({path:'/'}) 会命中 public 的 Home 工作台，
     * 由 Home.vue 跳转到第一个可访问菜单或展示 403（无限重定向消除）。
     */
    children: [
      {
        path: '',
        name: 'Home',
        component: () => import('@/views/Home.vue'),
        meta: { title: '工作台', public: true },
      },
      {
        path: 'users',
        name: 'UserList',
        component: () => import('@/views/UserList.vue'),
        meta: { title: '用户管理', icon: 'UserFilled', perm: 'system:user:manage' },
      },
      {
        path: 'roles',
        name: 'RoleList',
        component: () => import('@/views/RoleList.vue'),
        meta: { title: '角色管理', icon: 'Setting', perm: 'system:role:manage' },
      },
      {
        /**
         * UACA-012：密码过期时的强制落地页（共享守卫按 router.hasRoute 识别，
         * 其它服务未注册该路由即不受影响）。不挂 icon → 不进菜单。
         */
        path: 'change-password',
        name: 'ChangePassword',
        component: () => import('@/views/ChangePassword.vue'),
        meta: { title: '修改密码' },
      },
      {
        path: 'dicts',
        name: 'DictManagement',
        component: () => import('@/views/DictManagement.vue'),
        meta: { title: '字典管理', icon: 'Notebook', perm: 'system:dict:read' },
      },
      {
        path: 'system-config',
        name: 'SystemConfig',
        component: () => import('@/views/SystemConfig.vue'),
        meta: { title: '系统配置', icon: 'Setting', perm: 'system:config:read' },
      },
      {
        path: 'audit-logs',
        name: 'AuditLogs',
        component: () => import('@/views/AuditLogs.vue'),
        meta: { title: '操作日志', icon: 'Document', perm: 'system:audit:read' },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { public: true, title: '404' },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

setupGuards(router)

export default router
