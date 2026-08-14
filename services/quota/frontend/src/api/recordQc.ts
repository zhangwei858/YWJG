/**
 * 病历内涵质控模块 API
 * 融合 hospital-quality-platform 的 record_qc 模块
 */
import request from '@/utils/request'

// =====================================================
// 类型定义
// =====================================================

export interface RecordQCStats {
  overall: {
    total: number
    avg_score: number
    avg_diag: number
    avg_treat: number
    avg_time: number
    avg_logic: number
    excellent: number
    qualified: number
    need_fix: number
    total_defects: number
  }
  dept_stats: Array<{
    dept_id: number
    dept_name: string
    total: number
    avg_score: number
    need_fix: number
  }>
  type_stats: Array<{
    qc_type: string
    count: number
    avg_score: number
  }>
}

export interface RecordQCCase {
  id: number
  patient_name: string
  dept_name: string
  record_type: string
  qc_type: string
  score: number
  diagnosis_logic: number
  treatment_rationality: number
  record_timeliness: number
  logic_consistency: number
  defect_count: number
  defects: string | null
  qc_person: string | null
  qc_date: string
  status: string
}

export interface RecordQCCasesResult {
  total: number
  page: number
  page_size: number
  data: RecordQCCase[]
}

// =====================================================
// API 函数
// =====================================================

/** 获取内涵质控统计概览 */
export function getRecordQCStats(params?: {
  dept_id?: number
  qc_type?: string
  status?: string
}) {
  return request.get<RecordQCStats>('/record-qc/stats', { params })
}

/** 获取内涵质控病例分页列表 */
export function getRecordQCCases(params: {
  page?: number
  page_size?: number
  dept_id?: number
  qc_type?: string
  status?: string
  keyword?: string
  sort_field?: string
  sort_order?: string
}) {
  return request.get<RecordQCCasesResult>('/record-qc/cases', { params })
}

/** 创建内涵质控任务 */
export function createRecordQCCase(data: {
  department_id: number
  patient_name: string
  record_type: string
  qc_type: string
  score: number
  diagnosis_logic: number
  treatment_rationality: number
  record_timeliness: number
  logic_consistency: number
  defect_count?: number
  defects?: string
  qc_person_id?: number
  qc_date: string
}) {
  return request.post('/record-qc/cases', data)
}

/** 更新内涵质控任务 */
export function updateRecordQCCase(caseId: number, data: Partial<{
  department_id: number
  patient_name: string
  record_type: string
  qc_type: string
  score: number
  diagnosis_logic: number
  treatment_rationality: number
  record_timeliness: number
  logic_consistency: number
  defect_count: number
  defects: string
  qc_person_id: number
  qc_date: string
}>) {
  return request.put(`/record-qc/cases/${caseId}`, data)
}

/** 删除内涵质控任务（软删除） */
export function deleteRecordQCCase(caseId: number) {
  return request.delete(`/record-qc/cases/${caseId}`)
}
