/**
 * 病案分析报表（excel/ 目录 5 张样张）API。
 * 后端：/api/v1/drg/excel-reports/*（request 实例默认前缀 /api/v1/drg，
 * 此处必须用相对路径，全路径会被二次拼接导致 404）
 */
import request from '@/utils/request'

const BASE = '/excel-reports'

/** 可用月份 */
export interface ReportMonth {
  month: string
  cases: number
}

/** 医师医疗服务能力分析行 */
export interface PhysicianCapabilityRow {
  dept: string
  total: number
  surgery_ratio: number | null
  avg_los: number | null
  avg_cost: number | null
  avg_drug: number | null
  avg_material: number | null
  drug_ratio: number | null
  material_ratio: number | null
  surgeries: number
  avg_surgery_fee: number | null
  avg_surgery_material: number | null
  drg_groups: number
}

/** 医疗安全指标元数据 */
export interface SafetyIndicator {
  code: string
  name: string
  detectable: boolean
}

/** 医疗安全指标行（46 项动态列：{code}_count / {code}_rate） */
export interface MedicalSafetyRow {
  dept: string
  total: number
  surgeries: number
  [key: string]: string | number | null
}

/** 医疗质量行 */
export interface MedicalQualityRow {
  dept: string
  total: number
  surgery_ratio: number | null
  minimal_ratio: number | null
  level3_ratio: number | null
  level4_ratio: number | null
  complication_ratio: number | null
  inc1_infection_ratio: number | null
  low_risk_death_ratio: number | null
  avg_los: number | null
  transferred_down: number
}

/** 单病种质量行 */
export interface SingleDiseaseRow {
  disease: string
  total: number
  deaths: number
  antibiotic_used: number
  mortality_ratio: number | null
  avg_los: number | null
  avg_cost: number | null
  avg_drug: number | null
  avg_material: number | null
  drug_ratio: number | null
  material_ratio: number | null
  antibiotic_ratio: number | null
}

/** 手术分析行 */
export interface SurgeryAnalysisRow {
  dept: string
  total: number
  surgeries: number
  surgery_ratio: number | null
  avg_los: number | null
  avg_cost: number | null
  avg_drug: number | null
  avg_material: number | null
  drug_ratio: number | null
  material_ratio: number | null
  cmi: number | null
  grouped: number | null
  ungrouped: number | null
  level3: number
  level4: number
  level34: number
}

export type ExcelReportType =
  | 'physician_capability'
  | 'medical_safety'
  | 'medical_quality'
  | 'single_disease'
  | 'surgery_analysis'

/** 可用月份列表 */
export function getReportMonths() {
  return request.get<ReportMonth[]>(`${BASE}/months`)
}

/** 医师医疗服务能力分析 */
export function getPhysicianCapability(params?: { month_key?: string }) {
  return request.get<{ month_key: string | null; total_cases: number; total_surgeries: number; items: PhysicianCapabilityRow[] }>(
    `${BASE}/physician-capability`, { params }
  )
}

/** 医疗安全指标 */
export function getMedicalSafety(params?: { month_key?: string }) {
  return request.get<{ month_key: string | null; indicators: SafetyIndicator[]; items: MedicalSafetyRow[] }>(
    `${BASE}/medical-safety`, { params }
  )
}

/** 医疗质量 */
export function getMedicalQuality(params?: { month_key?: string }) {
  return request.get<{ month_key: string | null; low_risk_death_ratio_hospital: number | null; items: MedicalQualityRow[] }>(
    `${BASE}/medical-quality`, { params }
  )
}

/** 单病种质量 */
export function getSingleDisease(params?: { month_key?: string }) {
  return request.get<{ month_key: string | null; total_cases: number; items: SingleDiseaseRow[] }>(
    `${BASE}/single-disease`, { params }
  )
}

/** 手术分析 */
export function getSurgeryAnalysis(params?: { month_key?: string }) {
  return request.get<{
    month_key: string | null
    hospital: { cmi: number | null; grouped_cases: number; ungrouped_cases: number; note: string }
    items: SurgeryAnalysisRow[]
  }>(`${BASE}/surgery-analysis`, { params }
  )
}

/** 导出全量行 */
export function exportExcelReport(params: { report_type: ExcelReportType; month_key?: string }) {
  return request.get<{ report_type: string; month_key: string | null; total: number; items: Record<string, any>[] }>(
    `${BASE}/export`, { params }
  )
}
