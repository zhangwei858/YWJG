/**
 * 重大手术报告 API
 * 对应设计稿第4轮 §三 重大手术 API
 */
import request from '@/utils/request'

/** 手术报告申请参数 */
export interface SurgeryReportApplyData {
  physician_id: number
  dept_id?: number
  surgery_name: string
  surgery_level: number
  surgery_date: string
  anesthesiologist_id?: number
  assistant_ids?: number[]
  report_reason?: string
}

/** 手术报告列表项 */
export interface SurgeryReport {
  id: number
  report_no: string
  physician_name: string
  dept_name: string
  surgery_name: string
  surgery_level: number
  surgery_level_name: string
  surgery_date: string
  status: number
  status_name: string
  approved_at: string | null
  created_at: string
}

/** 手术报告详情 */
export interface SurgeryReportDetail extends SurgeryReport {
  physician_id: number
  dept_id: number | null
  anesthesiologist_id: number | null
  anesthesiologist_name: string
  assistant_ids: number[]
  report_reason: string
  approve_comment: string
  approved_by: number | null
  approver_name: string
}

/** 手术报告列表查询参数 */
export interface SurgeryQuery {
  page?: number
  page_size?: number
  status?: number
  physician_id?: number
  surgery_level?: number
}

/** 手术报告列表 */
export function getSurgeryReports(params: SurgeryQuery) {
  return request.get('/surgery-reports', { params })
}

/** 提交手术报告 */
export function applySurgeryReport(data: SurgeryReportApplyData) {
  return request.post('/surgery-reports', data)
}

/** 手术报告详情 */
export function getSurgeryReport(id: number) {
  return request.get(`/surgery-reports/${id}`)
}

/** 审批手术报告 */
export function approveSurgeryReport(id: number, data: {
  approved: boolean
  approve_comment?: string
}) {
  return request.post(`/surgery-reports/${id}/approve`, data)
}
