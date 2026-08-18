/**
 * data-front 路由配置（数据接入 + 跑批调度）
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('@/components/Layout/AppLayout.vue'),
    redirect: '/views',
    children: [
      {
        path: 'connections',
        name: 'ConnectionList',
        component: () => import('@/views/ConnectionList.vue'),
        meta: { title: '源库连接', icon: 'Connection', perm: 'df:monitor:read' },
      },
      {
        path: 'views',
        name: 'ViewList',
        component: () => import('@/views/ViewList.vue'),
        meta: { title: '视图清单', icon: 'List', perm: 'df:monitor:read' },
      },
      {
        path: 'views/mapping/:id',
        name: 'ViewMapping',
        component: () => import('@/views/ViewMapping.vue'),
        meta: { title: '映射配置', hidden: true, perm: 'df:monitor:read' },
      },
      {
        path: 'tasks',
        name: 'TaskCenter',
        component: () => import('@/views/TaskCenter.vue'),
        meta: { title: '跑批调度中心', icon: 'Timer', perm: 'df:monitor:read' },
      },
      {
        path: 'batches',
        name: 'BatchMonitor',
        component: () => import('@/views/BatchMonitor.vue'),
        meta: { title: '运行监控', icon: 'Monitor', perm: 'df:monitor:read' },
      },
      {
        path: 'preview',
        name: 'DataPreview',
        component: () => import('@/views/DataPreview.vue'),
        meta: { title: '数据预览', icon: 'View', perm: 'df:monitor:read' },
      },
      {
        path: 'imports',
        name: 'FileImport',
        component: () => import('@/views/FileImport.vue'),
        meta: { title: '文件导入', icon: 'Upload', perm: 'df:import:write' },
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
