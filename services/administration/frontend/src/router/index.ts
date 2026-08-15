/**
 * administration 路由配置
 * /medical-quality/* → 医疗质控与安全预警布局
 * /medical-admin/*  → 医务综合与人员管理布局
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { setupGuards } from './guards'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/medical-admin',
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { public: true, title: '登录' },
  },
  // ===== 医疗质控与安全预警 =====
  {
    path: '/medical-quality',
    component: () => import('@/components/Layout/MedicalQualityLayout.vue'),
    redirect: '/medical-quality/ward-rounds',
    children: [
      { path: 'ward-rounds', name: 'WardRounds', component: () => import('@/views/WardRounds.vue'), meta: { title: '三级查房', perm: 'ward_round:read' } },
      { path: 'drug-usage', name: 'DrugUsage', component: () => import('@/views/DrugUsage.vue'), meta: { title: '合理用药', perm: 'drug_usage:read' } },
      { path: 'mdt', name: 'MdtList', component: () => import('@/views/MdtList.vue'), meta: { title: 'MDT会诊', perm: 'mdt:read' } },
      { path: 'mdt/apply', name: 'MdtApply', component: () => import('@/views/MdtApply.vue'), meta: { title: '申请MDT', hidden: true, perm: 'mdt:create' } },
      { path: 'new-tech', name: 'NewTechList', component: () => import('@/views/NewTechList.vue'), meta: { title: '新技术准入', perm: 'new_tech:read' } },
      { path: 'new-tech/apply', name: 'NewTechApply', component: () => import('@/views/NewTechApply.vue'), meta: { title: '申请新技术', hidden: true, perm: 'new_tech:create' } },
      { path: 'incidents', name: 'IncidentList', component: () => import('@/views/IncidentList.vue'), meta: { title: '不良事件', perm: 'incident:read' } },
      { path: 'complaints', name: 'ComplaintList', component: () => import('@/views/ComplaintList.vue'), meta: { title: '医疗纠纷', perm: 'complaint:read' } },
      { path: 'complaints/:id', name: 'ComplaintDetail', component: () => import('@/views/ComplaintDetail.vue'), meta: { title: '投诉详情', hidden: true, perm: 'complaint:read' } },
      { path: 'risks/rules', name: 'RiskRules', component: () => import('@/views/RiskRules.vue'), meta: { title: '预警规则', perm: 'risk:read' } },
      { path: 'risks/alerts', name: 'RiskAlerts', component: () => import('@/views/RiskAlerts.vue'), meta: { title: '预警记录', perm: 'risk:read' } },
    ],
  },
  // ===== 医务综合与人员管理 =====
  {
    path: '/medical-admin',
    component: () => import('@/components/Layout/MedicalAdminLayout.vue'),
    redirect: '/medical-admin/physicians',
    children: [
      { path: 'physicians', name: 'PhysicianList', component: () => import('@/views/PhysicianList.vue'), meta: { title: '医师档案', perm: 'physician:read' } },
      { path: 'physicians/:id/edit', name: 'PhysicianEdit', component: () => import('@/views/PhysicianEdit.vue'), meta: { title: '编辑医师', hidden: true, perm: 'physician:read' } },
      { path: 'departments', name: 'DepartmentList', component: () => import('@/views/DepartmentList.vue'), meta: { title: '科室管理', perm: 'department:read' } },
      { path: 'credentials', name: 'CredentialList', component: () => import('@/views/CredentialList.vue'), meta: { title: '资质授权', perm: 'credential:read' } },
      { path: 'credentials/apply', name: 'CredentialApply', component: () => import('@/views/CredentialApply.vue'), meta: { title: '资质申请', hidden: true, perm: 'credential:apply' } },
      { path: 'credentials/approval', name: 'CredentialApproval', component: () => import('@/views/CredentialApproval.vue'), meta: { title: '审批工作台', hidden: true, perm: 'credential:approve' } },
      { path: 'credentials/expiry', name: 'CredentialExpiry', component: () => import('@/views/CredentialExpiry.vue'), meta: { title: '到期预警', hidden: true, perm: 'credential:read' } },
      { path: 'committees', name: 'CommitteeList', component: () => import('@/views/CommitteeList.vue'), meta: { title: '委员会管理', perm: 'committee:read' } },
      { path: 'committees/:id/meetings', name: 'CommitteeMeetings', component: () => import('@/views/CommitteeMeetings.vue'), meta: { title: '会议记录', hidden: true, perm: 'committee:read' } },
      { path: 'assessments', name: 'PhysicianAssessment', component: () => import('@/views/PhysicianAssessment.vue'), meta: { title: '医师考核', perm: 'assessment:read' } },
      { path: 'virtues', name: 'VirtueList', component: () => import('@/views/VirtueList.vue'), meta: { title: '医德医风', perm: 'virtue:read' } },
      { path: 'training/courses', name: 'TrainingCourses', component: () => import('@/views/TrainingCourses.vue'), meta: { title: '培训课程', perm: 'training:read' } },
      { path: 'training/exams', name: 'TrainingExams', component: () => import('@/views/TrainingExams.vue'), meta: { title: '考试管理', perm: 'training:read' } },
      { path: 'training/scores', name: 'TrainingScores', component: () => import('@/views/TrainingScores.vue'), meta: { title: '成绩统计', perm: 'training:read' } },
      { path: 'schedules', name: 'ScheduleList', component: () => import('@/views/ScheduleList.vue'), meta: { title: '排班管理', perm: 'schedule:read' } },
      { path: 'notices', name: 'NoticeList', component: () => import('@/views/NoticeList.vue'), meta: { title: '通知公告', perm: 'notice:read' } },
      { path: 'notices/:id', name: 'NoticeDetail', component: () => import('@/views/NoticeDetail.vue'), meta: { title: '通知详情', hidden: true, perm: 'notice:read' } },
      { path: 'policies', name: 'PolicyList', component: () => import('@/views/PolicyList.vue'), meta: { title: '制度体系', perm: 'policy:read' } },
      { path: 'surveys', name: 'SatisfactionSurvey', component: () => import('@/views/SatisfactionSurvey.vue'), meta: { title: '满意度调查', perm: 'survey:read' } },
      { path: 'med-admin', name: 'MedAdmin', component: () => import('@/views/MedAdmin.vue'), meta: { title: '医务管理', perm: 'med_admin:read' } },
      { path: 'supervisions', name: 'SupervisionList', component: () => import('@/views/SupervisionList.vue'), meta: { title: '督导检查', perm: 'supervision:read' } },
      { path: 'consultations', name: 'ConsultationList', component: () => import('@/views/ConsultationList.vue'), meta: { title: '会诊管理', perm: 'consultation:read' } },
      { path: 'consultations/apply', name: 'ConsultationApply', component: () => import('@/views/ConsultationApply.vue'), meta: { title: '发起会诊', hidden: true, perm: 'consultation:apply' } },
      { path: 'surgery-reports', name: 'SurgeryReportList', component: () => import('@/views/SurgeryReportList.vue'), meta: { title: '重大手术', perm: 'surgery:read' } },
      { path: 'surgery-reports/apply', name: 'SurgeryReportApply', component: () => import('@/views/SurgeryReportApply.vue'), meta: { title: '提交手术报告', hidden: true, perm: 'surgery:apply' } },
      { path: 'core-systems', name: 'CoreSystems', component: () => import('@/views/CoreSystems.vue'), meta: { title: '核心制度', perm: 'core_system:read' } },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/NotFound.vue'),
    meta: { public: true, title: '404' },
  },
]

const router = createRouter({ history: createWebHistory(), routes })
setupGuards(router)
export default router
