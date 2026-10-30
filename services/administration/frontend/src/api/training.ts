/**
 * 培训考试中心 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

// =====================================================
// 课程管理
// =====================================================
export interface Course {
  id: number
  course_code: string
  course_name: string
  course_type: string
  description: string
  cover_image_url: string
  duration_minutes: number
  difficulty_level: number
  max_enrollment: number
  start_date: string | null
  end_date: string | null
  pass_score: number
  status: number
  status_name: string
  question_count?: number
  enrollment_count?: number
  created_at: string
}

export interface CourseCreate {
  course_code: string
  course_name: string
  course_type: string
  description?: string
  cover_image_url?: string
  duration_minutes: number
  difficulty_level: number
  max_enrollment: number
  start_date?: string
  end_date?: string
  pass_score: number
  status: number
}

export interface CourseUpdate {
  course_name?: string
  course_type?: string
  description?: string
  cover_image_url?: string
  duration_minutes?: number
  difficulty_level?: number
  max_enrollment?: number
  start_date?: string
  end_date?: string
  pass_score?: number
  status?: number
}

/** 删除类操作通用响应 */
export interface TrainingDeleteResult {
  id: number
  message: string
}

/** 报名结果 */
export interface EnrollResult {
  enrollment_id: number | null
  message: string
}

/** 开考响应（题目不含答案） */
export interface ExamStartResult {
  enrollment_id: number
  course_id: number
  questions: Array<Pick<Question, 'id' | 'question_text' | 'question_type' | 'option_a' | 'option_b' | 'option_c' | 'option_d' | 'difficulty'>>
  total_questions: number
}

/** 交卷结果 */
export interface ExamSubmitResult {
  exam_id: number
  score: number
  passed: boolean
  total_questions: number
  correct_count: number
  submit_time: string
}

export function getCourseList(params?: { page?: number; page_size?: number; course_type?: string; status?: number; keyword?: string }): Promise<PageResult<Course>> {
  return request.get<PageResult<Course>>('/training/courses', { params })
}

export function getCourse(id: number): Promise<Course> {
  return request.get<Course>(`/training/courses/${id}`)
}

export function createCourse(data: CourseCreate): Promise<Course> {
  return request.post<Course>('/training/courses', data)
}

export function updateCourse(id: number, data: CourseUpdate): Promise<Course> {
  return request.put<Course>(`/training/courses/${id}`, data)
}

export function deleteCourse(id: number): Promise<TrainingDeleteResult> {
  return request.delete<TrainingDeleteResult>(`/training/courses/${id}`)
}

// =====================================================
// 题库管理
// =====================================================
export interface Question {
  id: number
  course_id: number
  question_text: string
  question_type: number
  question_type_name: string
  option_a: string
  option_b: string
  option_c: string
  option_d: string
  correct_answer: string
  explanation: string
  difficulty: number
  sort_order: number
  created_at: string
}

export interface QuestionCreate {
  question_text: string
  question_type: number
  option_a?: string
  option_b?: string
  option_c?: string
  option_d?: string
  correct_answer: string
  explanation?: string
  difficulty: number
  sort_order: number
}

export function getQuestionList(course_id: number, params?: { page?: number; page_size?: number }): Promise<PageResult<Question>> {
  return request.get<PageResult<Question>>(`/training/courses/${course_id}/questions`, { params })
}

export function createQuestion(course_id: number, data: QuestionCreate): Promise<Question> {
  return request.post<Question>(`/training/courses/${course_id}/questions`, data)
}

export function updateQuestion(id: number, data: Partial<QuestionCreate>): Promise<Question> {
  return request.put<Question>(`/training/questions/${id}`, data)
}

export function deleteQuestion(id: number): Promise<TrainingDeleteResult> {
  return request.delete<TrainingDeleteResult>(`/training/questions/${id}`)
}

// =====================================================
// 考试报名
// =====================================================
export function enrollCourse(course_id: number, physician_id: number): Promise<EnrollResult> {
  return request.post<EnrollResult>('/training/enroll', null, { params: { course_id, physician_id } })
}

// =====================================================
// 考试
// =====================================================
export function startExam(enrollment_id: number): Promise<ExamStartResult> {
  return request.post<ExamStartResult>(`/training/exams/${enrollment_id}/start`, {})
}

export function submitExam(enrollment_id: number, answers: Record<string, string>): Promise<ExamSubmitResult> {
  return request.post<ExamSubmitResult>(`/training/exams/${enrollment_id}/submit`, { answers })
}

// =====================================================
// 成绩统计
// =====================================================
export interface ScoreRecord {
  id: number
  enrollment_id: number
  course_name: string
  physician_name: string
  physician_code: string
  exam_score: number
  passed: boolean
  submit_time: string | null
  duration_seconds: number
}

export interface ScoreStatistics {
  total: number
  passed_count: number
  failed_count: number
  avg_score: number
  pass_rate: number
}

export function getScoreList(params?: { page?: number; page_size?: number; course_id?: number; physician_id?: number; passed?: number }): Promise<PageResult<ScoreRecord>> {
  return request.get<PageResult<ScoreRecord>>('/training/results', { params })
}

export function getScoreStatistics(course_id?: number): Promise<ScoreStatistics> {
  return request.get<ScoreStatistics>('/training/results/statistics', { params: course_id ? { course_id } : undefined })
}
