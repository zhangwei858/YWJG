/**
 * 会诊管理 API
 * 对应设计稿第4轮 §三 会诊管理 API
 */
import request from '@/utils/request'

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

/** 会诊列表（分页） */
export function getConsultations(params: ConsultationQuery) {
  return request.get('/consultations', { params })
}

/** 我的会诊申请 */
export function getMyConsultations() {
  return request.get('/consultations/my-apply')
}

/** 发起会诊申请 */
export function applyConsultation(data: ConsultationApplyData) {
  return request.post('/consultations', data)
}

/** 会诊详情 */
export function getConsultation(id: number) {
  return request.get(`/consultations/${id}`)
}

/** 审批会诊 */
export function approveConsultation(id: number, data: {
  approved: boolean
  approve_comment?: string
}) {
  return request.post(`/consultations/${id}/approve`, data)
}

/** 完成会诊（填写意见） */
export function completeConsultation(id: number, data: { consult_opinion: string }) {
  return request.post(`/consultations/${id}/complete`, data)
}
