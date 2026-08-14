/**
 * bern-drg 路由配置（DRG 查询）
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/components/Layout/AppLayout.vue'),
    redirect: '/drg-query',
    children: [
      {
        path: 'drg-query',
        name: 'DRGQuery',
        component: () => import('@/views/DRGQuery.vue'),
        meta: { title: 'DRG查询', icon: 'DataAnalysis', perm: 'drg:read' },
      },
      {
        path: 'surgery-level-query',
        name: 'SurgeryLevelQuery',
        component: () => import('@/views/SurgeryLevelQuery.vue'),
        meta: { title: '手术级别查询', icon: 'Files', perm: 'surgery:read' },
      },
      {
        path: 'quality-dashboard',
        name: 'QualityDashboard',
        component: () => import('@/views/QualityDashboard.vue'),
        meta: { title: '质量分析看板', icon: 'TrendCharts' },
      },
      {
        path: 'anomalies',
        name: 'DrgAnomalies',
        component: () => import('@/views/DrgAnomalies.vue'),
        meta: { title: '入组异常', icon: 'CircleClose', perm: 'drg:read' },
      },
      {
        path: 'groups/analysis',
        name: 'DrgGroupAnalysis',
        component: () => import('@/views/DrgGroupAnalysis.vue'),
        meta: { title: '病组分析', icon: 'DataAnalysis', perm: 'drg:read' },
      },
      {
        path: 'cases/:id',
        name: 'DrgCaseDetail',
        component: () => import('@/views/DrgCaseDetail.vue'),
        meta: { title: '病例明细', hidden: true, perm: 'drg:read' },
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
  history: createWebHistory(),
  routes,
})

setupGuards(router)

export default router
