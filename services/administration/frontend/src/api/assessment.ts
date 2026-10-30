/**
 * 医师考核 API
 */
import request from '@/utils/request'

/** 考核创建参数 */
export interface AssessmentCreateData {
  physician_id: number
  assessment_type: 'annual' | 'rotation' | 'daily'
  assessment_period: string
  clinical_skills?: number
  medical_quality?: number
  teaching_score?: number
  research_score?: number
  ethics_score?: number
  overall_score?: number
  assessment_result?: string
  comment?: string
}

/** 考核记录项 */
export interface Assessment {
  id: number
  physician_id: number
  physician_name: string
  assessment_period: string
  assessment_type: string
  assessment_type_name: string
  clinical_skills: number | null
  medical_quality: number | null
  teaching_score: number | null
  research_score: number | null
  ethics_score: number | null
  overall_score: number | null
  assessment_result: string
  comment: string
  assessor_id: number | null
  assessor_name: string
  created_by: number
  created_by_name: string
  created_at: string | null
}

/** 考核列表查询参数 */
export interface AssessmentQuery {
  page?: number
  page_size?: number
  physician_id?: number
  assessment_type?: string
}

/** 考核分页响应 */
export interface AssessmentList {
  items: Assessment[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

/** 获取考核列表 */
export function getAssessments(params: AssessmentQuery): Promise<AssessmentList> {
  return request.get<AssessmentList>('/assessments', { params })
}

/** 创建考核记录 */
export function createAssessment(data: AssessmentCreateData): Promise<Assessment> {
  return request.post<Assessment>('/assessments', data)
}

/** 获取考核详情 */
export function getAssessment(id: number): Promise<Assessment> {
  return request.get<Assessment>(`/assessments/${id}`)
}

/** 获取某医师所有考核记录 */
export function getAssessmentsByPhysician(physician_id: number) {
  return request.get<Assessment[]>(`/assessments/physician/${physician_id}`)
}
