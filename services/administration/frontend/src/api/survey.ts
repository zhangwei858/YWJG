/**
 * 满意度调查 API
 */
import request from '@/utils/request'

/** 问卷题目 */
export interface SurveyQuestion {
  question_text: string
  question_type: 'radio' | 'slider' | 'textarea'
  options?: string[]
  required: boolean
  weight: number
}

/** 创建问卷参数 */
export interface SurveyCreateData {
  title: string
  survey_type: 'outpatient' | 'inpatient' | 'staff'
  description?: string
  questions: SurveyQuestion[]
  start_date?: string
  end_date?: string
  target_dept_id?: number
  target_physician_id?: number
  anonymity: number
}

/** 问卷列表项 */
export interface SurveyItem {
  id: number
  survey_code: string
  survey_name: string
  survey_type: string
  survey_type_name: string
  target_dept_name: string
  target_physician_name: string
  start_date: string | null
  end_date: string | null
  anonymity: number
  status: number
  status_name: string
  response_count: number
  creator_name: string
  created_at: string | null
}

/** 统计结果 */
export interface StatQuestion {
  question_text: string
  question_type: string
  answer_count: number
  avg_score: number | null
  distribution: Record<string, number>
}

export interface SurveyStatistics {
  survey_id: number
  survey_name: string
  survey_type: string
  total_responses: number
  statistics: StatQuestion[]
}

/** 问卷分页列表 */
export interface SurveyListResult {
  items: SurveyItem[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

/** 问卷列表查询参数 */
export interface SurveyQuery {
  page?: number
  page_size?: number
  survey_type?: string
  status?: number
}

/** 提交答卷参数 */
export interface SubmitAnswerData {
  respondent_name?: string
  respondent_dept_id?: number
  respondent_physician_id?: number
  answers: Record<string, string | number>
  overall_rating?: number
  comment?: string
}

/** 问卷创建结果 */
export interface SurveyCreateResult {
  survey_id: number
  survey_code: string
  status: number
  status_name: string
}

/** 答卷提交结果 */
export interface SurveySubmitResult {
  response_id: number
  submitted: boolean
}

/** 问卷详情（列表项字段 + 描述与题目 JSON） */
export interface SurveyDetail extends SurveyItem {
  description: string
  question_json: SurveyQuestion[]
}

/** 问卷列表（分页） */
export function getSurveys(params: SurveyQuery): Promise<SurveyListResult> {
  return request.get<SurveyListResult>('/surveys', { params })
}

/** 创建问卷 */
export function createSurvey(data: SurveyCreateData): Promise<SurveyCreateResult> {
  return request.post<SurveyCreateResult>('/surveys', data)
}

/** 问卷详情 */
export function getSurvey(id: number): Promise<SurveyDetail> {
  return request.get<SurveyDetail>(`/surveys/${id}`)
}

/** 删除问卷 */
export function deleteSurvey(id: number): Promise<{ survey_id: number; deleted: boolean }> {
  return request.delete<{ survey_id: number; deleted: boolean }>(`/surveys/${id}`)
}

/** 发布问卷（草稿 → 进行中） */
export function publishSurvey(id: number) {
  return request.post<{ survey_id: number; status: number; status_name: string }>(`/surveys/${id}/publish`)
}

/** 提交答卷 */
export function submitResponse(surveyId: number, data: SubmitAnswerData): Promise<SurveySubmitResult> {
  return request.post<SurveySubmitResult>(`/surveys/${surveyId}/submit`, data)
}

/** 获取统计 */
export function getSurveyStatistics(surveyId: number) {
  return request.get<SurveyStatistics>(`/surveys/${surveyId}/statistics`)
}
