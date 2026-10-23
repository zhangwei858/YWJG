/**
 * DRG 入组异常 API
 */
import request from '@/utils/request'

// =====================================================
// 入组异常
// =====================================================

/** 异常类型枚举 */
export const ANOMALY_TYPE_MAP: Record<string, string> = {
  misgroup: '错误入组',
  high_cost: '高额费用',
  long_stay: '超长住院',
  low_weight: '低权重',
  death: '死亡病例',
  complication: '并发症/合并症',
}

/** 状态枚举 */
export const ANOMALY_STATUS_MAP: Record<number, string> = {
  0: '待处理',
  1: '处理中',
  2: '已解决',
  3: '已关闭',
}

export interface AnomalyCaseInfo {
  record_id: number | null
  patient_no: string
  patient_name: string
  gender: string
  age: string
  dept_code: string
  dept_name: string
  diagnosis_code: string
  diagnosis_name: string
  surgery_name: string
  los_days: number | null
  total_cost: number | null
  self_pay: number | null
  admit_date: string
  discharge_date: string
  attending_physician: string
}

export interface AnomalyHandleLog {
  id: number
  drg_code: string
  anomaly_type: string
  anomaly_type_name: string
  status: number
  status_name: string
  review_comment: string
  reviewer_name: string
  reviewed_at: string
  created_at: string
}

export interface Anomaly {
  id: number
  record_id: number
  drg_code: string
  drg_name: string
  anomaly_type: string
  anomaly_type_name: string
  severity: number
  status: number
  status_name: string
  review_comment: string
  created_at: string
  patient_no: string
  patient_name: string
  gender: string
  dept_name: string
  diagnosis_name: string
  los_days: number | null
  total_cost: number | null
}

export interface AnomalyDetail {
  id: number
  record_id: number
  drg_code: string
  drg_name: string
  anomaly_type: string
  anomaly_type_name: string
  severity: number
  status: number
  status_name: string
  anomaly_detail: string
  review_comment: string
  reviewer_name: string
  reviewed_at: string
  created_at: string
  updated_at: string
  case_info: AnomalyCaseInfo
  handle_logs: AnomalyHandleLog[]
}

/** 分页查询结果 */
export interface AnomalyListResult {
  total: number
  items: Anomaly[]
}

/** 查询参数 */
export interface AnomalyQueryParams {
  page?: number
  page_size?: number
  anomaly_type?: string
  status?: number
  drg_group?: string
  keyword?: string
  discharge_from?: string
  discharge_to?: string
}

/** 处理请求参数 */
export interface AnomalyHandleParams {
  status: number
  handle_remark?: string
}

export function getAnomalies(params: AnomalyQueryParams = {}) {
  return request.get<AnomalyListResult>('/anomalies', { params })
}

export function getAnomaly(anomalyId: number) {
  return request.get<AnomalyDetail>(`/anomalies/${anomalyId}`)
}

export function handleAnomaly(anomalyId: number, data: AnomalyHandleParams) {
  return request.post<AnomalyDetail>(`/anomalies/${anomalyId}/handle`, data)
}
