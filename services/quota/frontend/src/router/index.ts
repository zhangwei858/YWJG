/**
 * quota 路由配置
 * /analytics/* → 宏观决策与绩效评审布局
 * /qc/*        → 医疗质控与指标运维布局
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/analytics/overview',
  },
  // ===== 宏观决策与绩效评审 =====
  {
    path: '/analytics',
    component: () => import('@/components/Layout/AnalyticsLayout.vue'),
    redirect: '/analytics/overview',
    children: [
      { path: 'overview', name: 'MedicalOverview', component: () => import('@/views/analytics/MedicalOverview.vue'), meta: { title: '监测总览', perm: 'analytics' } },
      { path: 'dept', name: 'DeptAnalysis', component: () => import('@/views/analytics/DeptAnalysis.vue'), meta: { title: '科室分析', perm: 'analytics' } },
      { path: 'medical-service', name: 'MedicalServiceAnalysis', component: () => import('@/views/analytics/MedicalServiceAnalysis.vue'), meta: { title: '医疗服务分析', perm: 'analytics' } },
      { path: 'hqms-single-disease', name: 'HqmsSingleDisease', component: () => import('@/views/analytics/HqmsSingleDisease.vue'), meta: { title: 'HQMS单病种质量', perm: 'analytics' } },
      { path: 'guokao', name: 'GuokaoIndicators', component: () => import('@/views/analytics/GuokaoIndicators.vue'), meta: { title: '国考指标', perm: 'analytics' } },
      { path: 'quality', name: 'QualityMonitoring', component: () => import('@/views/analytics/QualityMonitoring.vue'), meta: { title: '医疗质量', perm: 'analytics' } },
      { path: 'single-disease', name: 'SingleDisease', component: () => import('@/views/analytics/SingleDisease.vue'), meta: { title: '单病种质量', perm: 'analytics' } },
      { path: 'records', name: 'MedicalRecords', component: () => import('@/views/analytics/MedicalRecords.vue'), meta: { title: '病案明细查询', perm: 'analytics' } },
      { path: 'assessment-overview', name: 'PHAssessmentOverview', component: () => import('@/views/assessment/Overview.vue'), meta: { title: '考核概览', perm: 'accreditation:read' } },
      { path: 'assessment-indicators', name: 'PHAssessmentIndicators', component: () => import('@/views/assessment/Indicators.vue'), meta: { title: '指标详情', perm: 'accreditation:read' } },
      { path: 'accreditation', name: 'Accreditation', component: () => import('@/views/Accreditation.vue'), meta: { title: '评审概览', perm: 'accreditation:read' } },
      { path: 'accreditation/indicators', name: 'AccreditationIndicators', component: () => import('@/views/accreditation/Indicators.vue'), meta: { title: '评审指标', perm: 'accreditation:read' } },
      { path: 'metrics/trend', name: 'MetricsTrend', component: () => import('@/views/MetricsTrend.vue'), meta: { title: '趋势分析', perm: 'metrics:read' } },
    ],
  },
  // ===== 医疗质控与指标运维 =====
  {
    path: '/qc',
    component: () => import('@/components/Layout/QcLayout.vue'),
    redirect: '/qc/homepage-qc',
    children: [
      { path: 'homepage-qc', name: 'HomepageQC', component: () => import('@/views/HomepageQC.vue'), meta: { title: '病案首页质控', perm: 'homepage_qc:read' } },
      { path: 'homepage-qc/defects', name: 'HomepageQCDefects', component: () => import('@/views/homepage-qc/Defects.vue'), meta: { title: '缺陷分析', perm: 'homepage_qc:read' } },
      { path: 'record-qc', name: 'RecordQC', component: () => import('@/views/RecordQC.vue'), meta: { title: '病历内涵质控', perm: 'record_qc:read' } },
      { path: 'record-qc/dimensions', name: 'RecordDimensions', component: () => import('@/views/record-qc/Dimensions.vue'), meta: { title: '维度分析', perm: 'record_qc:read' } },
      { path: 'metrics/config', name: 'MetricsConfig', component: () => import('@/views/MetricsConfig.vue'), meta: { title: '指标配置', perm: 'metrics:read' } },
      { path: 'metrics/dashboard', name: 'MetricsDashboard', component: () => import('@/views/MetricsDashboard.vue'), meta: { title: '指标看板', perm: 'metrics:read' } },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { public: true, title: '404' },
  },
]

const router = createRouter({ history: createWebHistory(import.meta.env.BASE_URL), routes })
setupGuards(router)
export default router
