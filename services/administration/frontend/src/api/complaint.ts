/**
 * 医疗纠纷管理 API
 */
import request from '@/utils/request'

/** 创建投诉参数 */
export interface ComplaintCreateData {
  title: string
  complainant_name?: string
  complaint_type?: string
  dept_id?: number
  involved_physician_id?: number
  severity_level?: number
  description?: string
}

/** 更新投诉参数 */
export interface ComplaintUpdateData {
  title?: string
  description?: string
  status?: number
  severity_level?: number
  handler_id?: number
}

/** 转办参数 */
export interface ComplaintTransferData {
  to_dept_id: number
  to_handler_id?: number | null
  reason?: string | null
}

/** 列表查询参数 */
export interface ComplaintQuery {
  page?: number
  page_size?: number
  status?: number
  complaint_type?: string
  dept_id?: number
}

/** 列表项 */
export interface Complaint {
  id: number
  complaint_no: string
  title: string
  complainant_name: string
  complaint_type: string
  severity_level: number
  severity_name: string
  status: number
  status_name: string
  dept_id: number | null
  dept_name: string
  involved_physician_id: number | null
  physician_name: string
  handler_id: number | null
  handler_name: string
  created_at: string | null
}

/** 详情 */
export interface ComplaintDetail extends Complaint {
  description: string
  result_summary: string
  assigned_at: string | null
  resolved_at: string | null
  created_by_name: string
  updated_by_name: string
  updated_at: string | null
  transfers: ComplaintTransferRecord[]
}

/** 转办记录 */
export interface ComplaintTransferRecord {
  id: number
  complaint_id: number
  from_dept_id: number | null
  from_dept_name: string
  to_dept_id: number
  to_dept_name: string
  to_handler_id: number | null
  to_handler_name: string
  reason: string
  transferred_by: number
  transferred_by_name: string
  transferred_at: string | null
}

/** 列表（分页） */
export function getComplaints(params: ComplaintQuery) {
  return request.get<{ items: Complaint[]; total: number; page: number; page_size: number; total_pages: number }>(
    '/complaints',
    { params },
  )
}

/** 创建 */
export function createComplaint(data: ComplaintCreateData) {
  return request.post<{ id: number; complaint_no: string; status: number; status_name: string }>(
    '/complaints',
    data,
  )
}

/** 详情 */
export function getComplaint(id: number) {
  return request.get<ComplaintDetail>(`/complaints/${id}`)
}

/** 更新 */
export function updateComplaint(id: number, data: ComplaintUpdateData) {
  return request.put<{ id: number; status: number; status_name: string }>(`/complaints/${id}`, data)
}

/** 转办 */
export function transferComplaint(id: number, data: ComplaintTransferData) {
  return request.post<{ transfer_id: number; transferred_at: string | null }>(
    `/complaints/${id}/transfer`,
    data,
  )
}
