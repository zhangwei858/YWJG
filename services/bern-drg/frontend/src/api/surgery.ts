/**
 * 手术级别查询 API
 */
import request from '@/utils/request'

export interface SurgeryRecord {
  id: number
  patient_no: string
  dept_name: string
  dx_code: string
  dx_name: string
  surgery_name: string
  surgery_level: string
  los_days: number | null
  total_cost: number | null
  self_pay: number | null
  discharge_way: string
  discharge_date: string | null
  gender: string
  age: string
  pay_way: string
  admission_way: string
  record_quality: string
}

export interface SurgeryLevelQuery {
  keyword?: string
  surgery_level?: number
  dept_code?: string
  month_key?: string
  page: number
  page_size: number
}

export interface SurgeryLevelResult {
  items: SurgeryRecord[]
  total: number
}

export function getSurgeryLevelRecords(params: SurgeryLevelQuery): Promise<SurgeryLevelResult> {
  return request.get<SurgeryLevelResult>('/surgery-level-query', { params })
}
