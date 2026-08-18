/**
 * bern-drg 路由配置（DRG 查询）
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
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
        path: 'indicator-reports/cost-control',
        name: 'CostControlReport',
        component: () => import('@/views/CostControlReport.vue'),
        meta: { title: '费用控制报表' },
      },
      {
        path: 'indicator-reports/medical-service',
        name: 'MedicalServiceReport',
        component: () => import('@/views/MedicalServiceReport.vue'),
        meta: { title: '医疗服务与安全' },
      },
      {
        path: 'indicator-reports/drg-structure',
        name: 'DrgStructureReport',
        component: () => import('@/views/DrgStructureReport.vue'),
        meta: { title: '疾病结构DRG' },
      },
      {
        path: 'excel-reports/physician-capability',
        name: 'PhysicianCapability',
        component: () => import('@/views/PhysicianCapability.vue'),
        meta: { title: '医师服务能力分析', perm: 'drg:read' },
      },
      {
        path: 'excel-reports/medical-safety',
        name: 'MedicalSafety',
        component: () => import('@/views/MedicalSafety.vue'),
        meta: { title: '医疗安全指标', perm: 'drg:read' },
      },
      {
        path: 'excel-reports/medical-quality',
        name: 'MedicalQualityReport',
        component: () => import('@/views/MedicalQuality.vue'),
        meta: { title: '医疗质量', perm: 'drg:read' },
      },
      {
        path: 'excel-reports/single-disease',
        name: 'SingleDiseaseQuality',
        component: () => import('@/views/SingleDiseaseQuality.vue'),
        meta: { title: '单病种质量', perm: 'drg:read' },
      },
      {
        path: 'excel-reports/surgery-analysis',
        name: 'SurgeryAnalysis',
        component: () => import('@/views/SurgeryAnalysis.vue'),
        meta: { title: '手术分析', perm: 'drg:read' },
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
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

setupGuards(router)

export default router
