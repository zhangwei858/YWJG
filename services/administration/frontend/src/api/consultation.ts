/**
 * 会诊管理 API
 * 对应设计稿第4轮 §三 会诊管理 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

/** 会诊申请参数 */
export interface ConsultationApplyData {
  type: 'internal' | 'external' | 'multidisciplinary'
  apply_dept_id: number
  target_dept_id?: number
  target_physician_id?: number
  consult_reason: string
  consult_type?: string
  required_time?: string
}

/** 会诊列表项 */
export interface Consultation {
  id: number
  consult_no: string
  type: string
  type_name: string
  apply_dept_name: string
  applicant_name: string
  target_dept_name: string
  target_physician_name: string
  consult_reason: string
  consult_type: string
  required_time: string | null
  status: number
  status_name: string
  created_at: string
}

/** 会诊详情 */
export interface ConsultationDetail extends Consultation {
  apply_dept_id: number
  applicant_id: number
  target_dept_id: number | null
  target_physician_id: number | null
  approve_comment: string
  consult_opinion: string
  consulted_at: string | null
  sms_notified: number
}

/** 会诊列表查询参数 */
export interface ConsultationQuery {
  page?: number
  page_size?: number
  status?: number
  type?: string
  apply_dept_id?: number
}

/** 会诊申请创建结果 */
export interface ConsultationApplyResult {
  consult_id: number
  consult_no: string
  status: number
  status_name: string
}

/** 会诊审批/完成结果 */
export interface ConsultationStatusResult {
  consult_id: number
  status: number
  status_name: string
}

/** 会诊列表（分页） */
export function getConsultations(params: ConsultationQuery): Promise<PageResult<Consultation>> {
  return request.get<PageResult<Consultation>>('/consultations', { params })
}

/** 我的会诊申请 */
export function getMyConsultations(): Promise<Consultation[]> {
  return request.get<Consultation[]>('/consultations/my-apply')
}

/** 发起会诊申请 */
export function applyConsultation(data: ConsultationApplyData): Promise<ConsultationApplyResult> {
  return request.post<ConsultationApplyResult>('/consultations', data)
}

/** 会诊详情 */
export function getConsultation(id: number): Promise<ConsultationDetail> {
  return request.get<ConsultationDetail>(`/consultations/${id}`)
}

/** 审批会诊 */
export function approveConsultation(id: number, data: {
  approved: boolean
  approve_comment?: string
}): Promise<ConsultationStatusResult> {
  return request.post<ConsultationStatusResult>(`/consultations/${id}/approve`, data)
}

/** 完成会诊（填写意见） */
export function completeConsultation(id: number, data: { consult_opinion: string }): Promise<ConsultationStatusResult> {
  return request.post<ConsultationStatusResult>(`/consultations/${id}/complete`, data)
}
