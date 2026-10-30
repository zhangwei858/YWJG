/**
 * 排班管理 API + 住院总医师 API
 * 对应设计稿第4轮 §三 排班 + 住院总 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

// =====================================================
// 排班
// =====================================================

/** 排班数据 */
export interface Schedule {
  id: number
  physician_id: number
  physician_name: string
  physician_code: string
  dept_id: number | null
  dept_name: string
  schedule_date: string
  shift_type: string
  shift_type_name: string
  status: number
  status_name: string
  substitute_id: number | null
  substitute_name: string
  remark: string
  created_at: string | null
}

/** 排班创建/更新参数 */
export interface ScheduleFormData {
  physician_id: number
  dept_id?: number
  schedule_date: string
  shift_type: 'morning' | 'afternoon' | 'night' | 'oncall'
  status: number
  substitute_id?: number
  remark?: string
}

/** 排班查询参数 */
export interface ScheduleQuery {
  page?: number
  page_size?: number
  dept_id?: number
  physician_id?: number
  start_date?: string
  end_date?: string
  shift_type?: string
}

/** 排班创建结果 */
export interface ScheduleCreateResult {
  id: number
  schedule_date: string
  shift_type: string
}

/** 排班列表 */
export function getSchedules(params: ScheduleQuery): Promise<PageResult<Schedule>> {
  return request.get<PageResult<Schedule>>('/schedules', { params })
}

/** 我的排班 */
export function getMySchedule(): Promise<Schedule[]> {
  return request.get<Schedule[]>('/schedules/my-schedule')
}

/** 创建排班 */
export function createSchedule(data: ScheduleFormData): Promise<ScheduleCreateResult> {
  return request.post<ScheduleCreateResult>('/schedules', data)
}

/** 更新排班 */
export function updateSchedule(id: number, data: ScheduleFormData): Promise<ScheduleCreateResult> {
  return request.put<ScheduleCreateResult>(`/schedules/${id}`, data)
}

/** 删除排班 */
export function deleteSchedule(id: number): Promise<void> {
  return request.delete<void>(`/schedules/${id}`)
}

// =====================================================
// 住院总医师
// =====================================================

/** 住院总申请 */
export interface Residency {
  id: number
  physician_id: number
  physician_name: string
  physician_code: string
  dept_id: number | null
  dept_name: string
  start_date: string
  end_date: string
  status: number
  status_name: string
  approve_comment: string
  approved_by: number | null
  approver_name: string
  approved_at: string | null
  created_at: string
}

/** 住院总申请参数 */
export interface ResidencyApplyData {
  physician_id: number
  dept_id?: number
  start_date: string
  end_date: string
}

/** 住院总列表查询参数 */
export interface ResidencyQuery {
  page?: number
  page_size?: number
  status?: number
  physician_id?: number
}

/** 住院总申请创建结果 */
export interface ResidencyApplyResult {
  id: number
  status: number
  status_name: string
}

/** 住院总审批结果 */
export interface ResidencyApproveResult {
  id: number
  status: number
  status_name: string
}

/** 住院总列表 */
export function getResidencies(params: ResidencyQuery): Promise<PageResult<Residency>> {
  return request.get<PageResult<Residency>>('/residency-totals', { params })
}

/** 提交住院总申请 */
export function applyResidency(data: ResidencyApplyData): Promise<ResidencyApplyResult> {
  return request.post<ResidencyApplyResult>('/residency-totals', data)
}

/** 审批住院总申请 */
export function approveResidency(id: number, data: {
  approved: boolean
  approve_comment?: string
}): Promise<ResidencyApproveResult> {
  return request.post<ResidencyApproveResult>(`/residency-totals/${id}/approve`, data)
}
