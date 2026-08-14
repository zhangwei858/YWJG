/**
 * administration 路由配置（医政管理 + 质控执行）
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
    redirect: '/physicians',
    children: [
      { path: 'physicians', name: 'PhysicianList', component: () => import('@/views/PhysicianList.vue'), meta: { title: '医师档案', icon: 'User', perm: 'physician:read' } },
      { path: 'physicians/:id/edit', name: 'PhysicianEdit', component: () => import('@/views/PhysicianEdit.vue'), meta: { title: '编辑医师', hidden: true, perm: 'physician:read' } },
      { path: 'departments', name: 'DepartmentList', component: () => import('@/views/DepartmentList.vue'), meta: { title: '科室管理', icon: 'OfficeBuilding', perm: 'department:read' } },
      { path: 'credentials', name: 'CredentialList', component: () => import('@/views/CredentialList.vue'), meta: { title: '资质授权', icon: 'DocumentChecked', perm: 'credential:read' } },
      { path: 'credentials/apply', name: 'CredentialApply', component: () => import('@/views/CredentialApply.vue'), meta: { title: '资质申请', hidden: true, perm: 'credential:apply' } },
      { path: 'credentials/approval', name: 'CredentialApproval', component: () => import('@/views/CredentialApproval.vue'), meta: { title: '审批工作台', hidden: true, perm: 'credential:approve' } },
      { path: 'credentials/expiry', name: 'CredentialExpiry', component: () => import('@/views/CredentialExpiry.vue'), meta: { title: '到期预警', hidden: true, perm: 'credential:read' } },
      { path: 'supervisions', name: 'SupervisionList', component: () => import('@/views/SupervisionList.vue'), meta: { title: '督导检查', icon: 'View', perm: 'supervision:read' } },
      { path: 'incidents', name: 'IncidentList', component: () => import('@/views/IncidentList.vue'), meta: { title: '不良事件', icon: 'Warning', perm: 'incident:read' } },
      { path: 'virtues', name: 'VirtueList', component: () => import('@/views/VirtueList.vue'), meta: { title: '医德医风', icon: 'Star', perm: 'virtue:read' } },
      { path: 'consultations', name: 'ConsultationList', component: () => import('@/views/ConsultationList.vue'), meta: { title: '会诊管理', icon: 'ChatDotRound', perm: 'consultation:read' } },
      { path: 'consultations/apply', name: 'ConsultationApply', component: () => import('@/views/ConsultationApply.vue'), meta: { title: '发起会诊', hidden: true, perm: 'consultation:apply' } },
      { path: 'surgery-reports', name: 'SurgeryReportList', component: () => import('@/views/SurgeryReportList.vue'), meta: { title: '重大手术', icon: 'FirstAidKit', perm: 'surgery:read' } },
      { path: 'surgery-reports/apply', name: 'SurgeryReportApply', component: () => import('@/views/SurgeryReportApply.vue'), meta: { title: '提交手术报告', hidden: true, perm: 'surgery:apply' } },
      { path: 'schedules', name: 'ScheduleList', component: () => import('@/views/ScheduleList.vue'), meta: { title: '排班管理', icon: 'Calendar', perm: 'schedule:read' } },
      { path: 'notices', name: 'NoticeList', component: () => import('@/views/NoticeList.vue'), meta: { title: '通知公告', icon: 'Bell', perm: 'notice:read' } },
      { path: 'notices/:id', name: 'NoticeDetail', component: () => import('@/views/NoticeDetail.vue'), meta: { title: '通知详情', hidden: true, perm: 'notice:read' } },
      { path: 'policies', name: 'PolicyList', component: () => import('@/views/PolicyList.vue'), meta: { title: '制度文档', icon: 'Document', perm: 'policy:read' } },
      { path: 'ward-rounds', name: 'WardRounds', component: () => import('@/views/WardRounds.vue'), meta: { title: '三级查房', icon: 'User', perm: 'ward_round:read' } },
      { path: 'drug-usage', name: 'DrugUsage', component: () => import('@/views/DrugUsage.vue'), meta: { title: '合理用药', icon: 'Document', perm: 'drug_usage:read' } },
      { path: 'qc-alerts', name: 'QcAlerts', component: () => import('@/views/QcAlerts.vue'), meta: { title: '预警管理', icon: 'Bell', perm: 'qc_alert:read' } },
      { path: 'med-admin', name: 'MedAdmin', component: () => import('@/views/MedAdmin.vue'), meta: { title: '医务管理', icon: 'Setting', perm: 'med_admin:read' } },
      { path: 'system/users', name: 'UserList', component: () => import('@/views/UserList.vue'), meta: { title: '用户管理', icon: 'UserFilled', perm: 'system_users' } },
      { path: 'mdt', name: 'MdtList', component: () => import('@/views/MdtList.vue'), meta: { title: 'MDT管理', icon: 'Share', perm: 'mdt:read' } },
      { path: 'mdt/apply', name: 'MdtApply', component: () => import('@/views/MdtApply.vue'), meta: { title: '申请MDT', hidden: true, perm: 'mdt:create' } },
      { path: 'complaints', name: 'ComplaintList', component: () => import('@/views/ComplaintList.vue'), meta: { title: '医疗纠纷', icon: 'BellFilled', perm: 'complaint:read' } },
      { path: 'complaints/:id', name: 'ComplaintDetail', component: () => import('@/views/ComplaintDetail.vue'), meta: { title: '投诉详情', hidden: true, perm: 'complaint:read' } },
      { path: 'core-systems', name: 'CoreSystems', component: () => import('@/views/CoreSystems.vue'), meta: { title: '核心制度', icon: 'DocumentChecked', perm: 'core_system:read' } },
      { path: 'training/courses', name: 'TrainingCourses', component: () => import('@/views/TrainingCourses.vue'), meta: { title: '培训课程', icon: 'VideoPlay', perm: 'training:read' } },
      { path: 'training/exams', name: 'TrainingExams', component: () => import('@/views/TrainingExams.vue'), meta: { title: '考试管理', icon: 'Document', perm: 'training:read' } },
      { path: 'training/scores', name: 'TrainingScores', component: () => import('@/views/TrainingScores.vue'), meta: { title: '成绩统计', icon: 'DataBoard', perm: 'training:read' } },
      { path: 'risks/rules', name: 'RiskRules', component: () => import('@/views/RiskRules.vue'), meta: { title: '预警规则', icon: 'Setting', perm: 'risk:read' } },
      { path: 'risks/alerts', name: 'RiskAlerts', component: () => import('@/views/RiskAlerts.vue'), meta: { title: '风险预警', icon: 'Warning', perm: 'risk:read' } },
      { path: 'assessments', name: 'PhysicianAssessment', component: () => import('@/views/PhysicianAssessment.vue'), meta: { title: '医师考核', icon: 'Rank', perm: 'assessment:read' } },
      { path: 'new-tech', name: 'NewTechList', component: () => import('@/views/NewTechList.vue'), meta: { title: '新技术准入', icon: 'Lightning', perm: 'new_tech:read' } },
      { path: 'new-tech/apply', name: 'NewTechApply', component: () => import('@/views/NewTechApply.vue'), meta: { title: '申请新技术', hidden: true, perm: 'new_tech:create' } },
      { path: 'committees', name: 'CommitteeList', component: () => import('@/views/CommitteeList.vue'), meta: { title: '委员会管理', icon: 'Connection', perm: 'committee:read' } },
      { path: 'committees/:id/meetings', name: 'CommitteeMeetings', component: () => import('@/views/CommitteeMeetings.vue'), meta: { title: '会议记录', hidden: true, perm: 'committee:read' } },
      { path: 'surveys', name: 'SatisfactionSurvey', component: () => import('@/views/SatisfactionSurvey.vue'), meta: { title: '满意度调查', icon: 'ChatLineSquare', perm: 'survey:read' } },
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
