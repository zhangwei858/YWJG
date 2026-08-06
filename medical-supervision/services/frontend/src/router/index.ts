/**
 * 路由配置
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
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '工作台', icon: 'Odometer' },
      },
      {
        path: 'physicians',
        name: 'PhysicianList',
        component: () => import('@/views/PhysicianList.vue'),
        meta: { title: '医师档案', icon: 'User', perm: 'physician:read' },
      },
      {
        path: 'physicians/:id/edit',
        name: 'PhysicianEdit',
        component: () => import('@/views/PhysicianEdit.vue'),
        meta: { title: '编辑医师', hidden: true },
      },
      {
        path: 'departments',
        name: 'DepartmentList',
        component: () => import('@/views/DepartmentList.vue'),
        meta: { title: '科室管理', icon: 'OfficeBuilding', perm: 'department:read' },
      },
      {
        path: 'credentials',
        name: 'CredentialList',
        component: () => import('@/views/CredentialList.vue'),
        meta: { title: '资质授权', icon: 'DocumentChecked', perm: 'credential:read' },
      },
      {
        path: 'credentials/apply',
        name: 'CredentialApply',
        component: () => import('@/views/CredentialApply.vue'),
        meta: { title: '资质申请', hidden: true, perm: 'credential:apply' },
      },
      {
        path: 'credentials/approval',
        name: 'CredentialApproval',
        component: () => import('@/views/CredentialApproval.vue'),
        meta: { title: '审批工作台', hidden: true, perm: 'credential:approve' },
      },
      {
        path: 'credentials/expiry',
        name: 'CredentialExpiry',
        component: () => import('@/views/CredentialExpiry.vue'),
        meta: { title: '到期预警', hidden: true, perm: 'credential:read' },
      },
      {
        path: 'supervisions',
        name: 'SupervisionList',
        component: () => import('@/views/SupervisionList.vue'),
        meta: { title: '督导检查', icon: 'View', perm: 'supervision:read' },
      },
      {
        path: 'incidents',
        name: 'IncidentList',
        component: () => import('@/views/IncidentList.vue'),
        meta: { title: '不良事件', icon: 'Warning', perm: 'incident:read' },
      },
      {
        path: 'virtues',
        name: 'VirtueList',
        component: () => import('@/views/VirtueList.vue'),
        meta: { title: '医德医风', icon: 'Star', perm: 'virtue:read' },
      },
      // 第4轮：核心制度+医政管理
      {
        path: 'consultations',
        name: 'ConsultationList',
        component: () => import('@/views/ConsultationList.vue'),
        meta: { title: '会诊管理', icon: 'ChatDotRound', perm: 'consultation:read' },
      },
      {
        path: 'consultations/apply',
        name: 'ConsultationApply',
        component: () => import('@/views/ConsultationApply.vue'),
        meta: { title: '发起会诊', hidden: true, perm: 'consultation:apply' },
      },
      {
        path: 'surgery-reports',
        name: 'SurgeryReportList',
        component: () => import('@/views/SurgeryReportList.vue'),
        meta: { title: '重大手术', icon: 'FirstAidKit', perm: 'surgery:read' },
      },
      {
        path: 'surgery-reports/apply',
        name: 'SurgeryReportApply',
        component: () => import('@/views/SurgeryReportApply.vue'),
        meta: { title: '提交手术报告', hidden: true, perm: 'surgery:apply' },
      },
      {
        path: 'schedules',
        name: 'ScheduleList',
        component: () => import('@/views/ScheduleList.vue'),
        meta: { title: '排班管理', icon: 'Calendar', perm: 'schedule:read' },
      },
      {
        path: 'notices',
        name: 'NoticeList',
        component: () => import('@/views/NoticeList.vue'),
        meta: { title: '通知公告', icon: 'Bell', perm: 'notice:read' },
      },
      {
        path: 'notices/:id',
        name: 'NoticeDetail',
        component: () => import('@/views/NoticeDetail.vue'),
        meta: { title: '通知详情', hidden: true, perm: 'notice:read' },
      },
      {
        path: 'policies',
        name: 'PolicyList',
        component: () => import('@/views/PolicyList.vue'),
        meta: { title: '制度文档', icon: 'Document', perm: 'policy:read' },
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
      // 第6轮：系统管理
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
      // 第5轮：质量分析看板 + 院领导驾驶舱
      {
        path: 'quality-dashboard',
        name: 'QualityDashboard',
        component: () => import('@/views/QualityDashboard.vue'),
        meta: { title: '质量分析看板', icon: 'TrendCharts', perm: 'quality:read' },
      },
      {
        path: 'leader-dashboard',
        name: 'LeaderDashboard',
        component: () => import('@/views/LeaderDashboard.vue'),
        meta: { title: '院领导驾驶舱', icon: 'FullScreen', perm: 'dashboard:read' },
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
