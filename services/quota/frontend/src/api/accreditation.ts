/**
 * 等级评审模块 API
 * 融合 hospital-quality-platform 的 accreditation 模块
 */
import request from '@/utils/request'

export interface AccreditationIndicator {
  id: number
  indicator_code: string
  indicator_name: string
  category: string
  requirement: string
  target_value: string
  unit: string
  is_key: number
  compliance_rate: number
  status: string
  evaluator: string
  eval_date: string
  evidence: string
  issues: string
}

export interface AccreditationSection {
  id: number
  section_number: string
  section_name: string
  description: string
  indicators: AccreditationIndicator[]
}

export interface AccreditationChapter {
  id: number
  part: number
  chapter_number: string
  chapter_name: string
  description: string
  sections: AccreditationSection[]
}

export interface AccreditationOverview {
  grade: string
  grade_desc: string
  overallRate: number
  keyCompliantRate: number
  excellentRate: number
  totalIndicators: number
  keyIndicators: number
  chapterStats: Array<{
    id: number
    chapter_number: string
    chapter_name: string
    part: number
    total_indicators: number
    key_indicators: number
    avg_rate: number
    compliant: number
    partial: number
    noncompliant: number
  }>
  categoryStats: Array<{ category: string; total: number; avg_rate: number; compliant: number }>
  scoreStats: Array<{ status: string; count: number }>
}

/** 获取等级评审总览 */
export function getAccreditationOverview() {
  return request.get<AccreditationOverview>('/accreditation/overview')
}

/** 获取章节-小节-指标树 */
export function getAccreditationChapters() {
  return request.get<AccreditationChapter[]>('/accreditation/chapters')
}

/** 获取单个小节指标详情 */
export function getAccreditationSection(sectionId: number) {
  return request.get<{ indicators: AccreditationIndicator[] }>(`/accreditation/section/${sectionId}`)
}

/** 更新评审评分 */
export function updateAccreditationScore(
  indicatorId: number,
  data: {
    compliance_rate: number
    status: string
    evaluator?: string
    evidence?: string
    issues?: string
  }
) {
  return request.put(`/accreditation/scores/${indicatorId}`, null, { params: data })
}
