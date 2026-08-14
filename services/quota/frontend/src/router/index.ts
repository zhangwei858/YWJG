/**
 * quota 路由配置（运营决策中心 + 病历质控）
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
    redirect: '/analytics/overview',
    children: [
      { path: 'analytics/overview', name: 'MedicalOverview', component: () => import('@/views/analytics/MedicalOverview.vue'), meta: { title: '监测总览', icon: 'DataAnalysis', perm: 'analytics' } },
      { path: 'analytics/disease', name: 'DiseaseGroupAnalysis', component: () => import('@/views/analytics/DiseaseGroupAnalysis.vue'), meta: { title: 'DRG病组分析', perm: 'analytics' } },
      { path: 'analytics/dept', name: 'DeptAnalysis', component: () => import('@/views/analytics/DeptAnalysis.vue'), meta: { title: '科室分析', perm: 'analytics' } },
      { path: 'analytics/guokao', name: 'GuokaoIndicators', component: () => import('@/views/analytics/GuokaoIndicators.vue'), meta: { title: '国考指标', perm: 'analytics' } },
      { path: 'analytics/quality', name: 'QualityMonitoring', component: () => import('@/views/analytics/QualityMonitoring.vue'), meta: { title: '医疗质量', perm: 'analytics' } },
      { path: 'analytics/single-disease', name: 'SingleDisease', component: () => import('@/views/analytics/SingleDisease.vue'), meta: { title: '单病种质量', perm: 'analytics' } },
      { path: 'analytics/records', name: 'MedicalRecords', component: () => import('@/views/analytics/MedicalRecords.vue'), meta: { title: '病案明细查询', perm: 'analytics' } },
      { path: 'record-qc', name: 'RecordQC', component: () => import('@/views/RecordQC.vue'), meta: { title: '病历内涵质控', icon: 'Reading', perm: 'record_qc:read' } },
      { path: 'record-qc/dimensions', name: 'RecordDimensions', component: () => import('@/views/record-qc/Dimensions.vue'), meta: { title: '维度分析', perm: 'record_qc:read' } },
      { path: 'homepage-qc', name: 'HomepageQC', component: () => import('@/views/HomepageQC.vue'), meta: { title: '病案首页质控', icon: 'EditPen', perm: 'homepage_qc:read' } },
      { path: 'homepage-qc/defects', name: 'HomepageQCDefects', component: () => import('@/views/homepage-qc/Defects.vue'), meta: { title: '缺陷分析', perm: 'homepage_qc:read' } },
      { path: 'accreditation', name: 'Accreditation', component: () => import('@/views/Accreditation.vue'), meta: { title: '等级评审', icon: 'Trophy', perm: 'accreditation:read' } },
      { path: 'accreditation/indicators', name: 'AccreditationIndicators', component: () => import('@/views/accreditation/Indicators.vue'), meta: { title: '评审指标', perm: 'accreditation:read' } },
      { path: 'accreditation/assessment-overview', name: 'PHAssessmentOverview', component: () => import('@/views/assessment/Overview.vue'), meta: { title: '考核概览', perm: 'accreditation:read' } },
      { path: 'accreditation/assessment-indicators', name: 'PHAssessmentIndicators', component: () => import('@/views/assessment/Indicators.vue'), meta: { title: '指标详情', perm: 'accreditation:read' } },
      { path: 'metrics/config', name: 'MetricsConfig', component: () => import('@/views/MetricsConfig.vue'), meta: { title: '指标配置', icon: 'Setting', perm: 'metrics:read' } },
      { path: 'metrics/dashboard', name: 'MetricsDashboard', component: () => import('@/views/MetricsDashboard.vue'), meta: { title: '指标看板', icon: 'DataBoard', perm: 'metrics:read' } },
      { path: 'metrics/trend', name: 'MetricsTrend', component: () => import('@/views/MetricsTrend.vue'), meta: { title: '趋势分析', icon: 'TrendCharts', perm: 'metrics:read' } },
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
