/**
 * Dashboard API（第5轮）
 */
import request from '@/utils/request'
import type { AxiosResponse } from 'axios'

// 工作台概览
export interface StatCard {
  code: string
  title: string
  value: number
  unit: string
  color: string
  bg?: string
  icon?: string
  onClick?: () => void
}

export interface KPI {
  active_physicians: number
  monthly_incidents: number
  supervision_pass_rate: number
}

export interface OverviewResponse {
  stat_cards: StatCard[]
  kpi: KPI
  user_info: {
    user_id: number
    role_code: string
    dept_id: number | null
  }
}

export function getDashboardOverview(params?: { dept_id?: number }): Promise<any> {
  return request.get('/dashboard/overview', { params }) as Promise<any>
}

// 待办事项
export interface PendingTask {
  task_type: string
  task_id: number
  title: string
  link: string
  created_at: string | null
  priority: string  // urgent | high | warning | info
}

export function getPendingTasks(params?: {
  task_type?: string
  status?: number
  limit?: number
}): Promise<any> {
  return request.get('/dashboard/pending-tasks', { params }) as Promise<any>
}

// 预警通知
export interface AlertItem {
  alert_type: string
  alert_id: number
  title: string
  detail: string
  severity: string  // expired | urgent | warning | notice
  dept_name: string  // CM-019：三类预警（资质/督导/不良事件）后端均已带科室名，无值时为空串
  link: string
  created_at: string | null
}

export function getAlerts(params?: {
  alert_type?: string
  severity?: string
  limit?: number
}): Promise<any> {
  return request.get('/dashboard/alerts', { params }) as Promise<any>
}

// 快捷入口
export interface QuickAction {
  code: string
  title: string
  path: string
  icon: string
  color: string
}

export function getQuickActions(): Promise<any> {
  return request.get('/dashboard/quick-actions') as Promise<any>
}

// 全局搜索
export interface SearchResult {
  keyword: string
  total: number
  results: {
    physicians: Array<{
      id: number
      name: string
      code: string
      practice_no: string
      title_level: string
      dept_name: string
      status: number
      link: string
    }>
    departments: Array<{
      id: number
      dept_code: string
      dept_name: string
      category: string
      link: string
    }>
    policies: Array<{
      id: number
      title: string
      doc_no: string
      category: string
      version: string
      link: string
    }>
  }
}

export function globalSearch(params: {
  keyword: string
  category?: string
  limit?: number
}): Promise<any> {
  return request.get('/dashboard/search', { params }) as Promise<any>
}

// 院领导驾驶舱
export interface LeaderKPI {
  total_physicians: number
  credential_compliance_rate: number
  supervision_pass_rate: number
}

export interface CredentialAlerts {
  urgent: number
  warning: number
  notice: number
}

export interface LeaderDashboard {
  kpi: LeaderKPI
  credential_alerts: CredentialAlerts
  incident_trend: Array<{ month: string; count: number; severe_count: number }>
  dept_ranking: Array<{
    dept_id: number
    dept_name: string
    total_checks: number
    passed_checks: number
    pass_rate: number
  }>
  core_system_trend: {
    months: string[]
    series: Array<{
      check_type: string
      check_type_name: string
      points: Array<{ month: string; count: number }>
    }>
  }
}

export function getLeaderDashboard(): Promise<any> {
  return request.get('/dashboard/leader') as Promise<any>
}
