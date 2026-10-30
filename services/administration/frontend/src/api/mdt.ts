/**
 * MDT 会诊管理 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

/** MDT 申请参数 */
export interface MdtApplyData {
  title: string
  disease_type?: string
  apply_dept_id: number
  apply_reason: string
  planned_time?: string
  location?: string
}

/** MDT 列表项 */
export interface MdtItem {
  id: number
  mdt_no: string
  title: string
  disease_type: string
  apply_dept_id: number
  apply_dept_name: string
  applicant_id: number
  applicant_name: string
  planned_time: string | null
  location: string
  status: number
  status_name: string
  created_at: string
}

/** MDT 详情（含参与人员） */
export interface MdtDetail extends MdtItem {
  actual_time: string | null
  conclusion: string
  follow_up_plan: string
  members: MdtMember[]
}

/** MDT 参与人员 */
export interface MdtMember {
  id: number
  physician_id: number
  physician_name: string
  practitioner_no: string
  dept_id: number
  dept_name: string
  role: string
  opinions: string
  confirmed_at: string | null
}

/** MDT 列表查询参数 */
export interface MdtQuery {
  page?: number
  page_size?: number
  status?: number
  apply_dept_id?: number
  keyword?: string
}

/** MDT 申请创建结果 */
export interface MdtApplyResult {
  id: number
  mdt_no: string
  status: number
  status_name: string
}

/** MDT 审批/完成结果 */
export interface MdtStatusResult {
  id: number
  status: number
  status_name: string
}

/** MDT 成员添加结果 */
export interface MdtMemberAddResult {
  id: number
  mdt_id: number
  physician_id: number
  role: string
}

/** MDT 列表（分页） */
export function getMdtList(params: MdtQuery): Promise<PageResult<MdtItem>> {
  return request.get<PageResult<MdtItem>>('/mdt', { params })
}

/** MDT 详情 */
export function getMdt(id: number): Promise<MdtDetail> {
  return request.get<MdtDetail>(`/mdt/${id}`)
}

/** 申请 MDT */
export function applyMdt(data: MdtApplyData): Promise<MdtApplyResult> {
  return request.post<MdtApplyResult>('/mdt', data)
}

/** 审批 MDT */
export function approveMdt(id: number, data: { approved: boolean; comment?: string }): Promise<MdtStatusResult> {
  return request.post<MdtStatusResult>(`/mdt/${id}/approve`, data)
}

/** 添加参与人员 */
export function addMdtMember(id: number, data: { physician_id: number; role?: string }): Promise<MdtMemberAddResult> {
  return request.post<MdtMemberAddResult>(`/mdt/${id}/members`, data)
}

/** 完成 MDT */
export function completeMdt(id: number, data: {
  conclusion?: string
  follow_up_date?: string
  follow_up_result?: string
}): Promise<MdtStatusResult> {
  return request.post<MdtStatusResult>(`/mdt/${id}/complete`, data)
}
