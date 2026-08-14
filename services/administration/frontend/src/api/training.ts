/**
 * 培训考试中心 API
 */
import request from '@/utils/request'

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

export function getCourseList(params?: { page?: number; page_size?: number; course_type?: string; status?: number; keyword?: string }) {
  return request.get('/training/courses', { params })
}

export function getCourse(id: number) {
  return request.get(`/training/courses/${id}`)
}

export function createCourse(data: CourseCreate) {
  return request.post('/training/courses', data)
}

export function updateCourse(id: number, data: CourseUpdate) {
  return request.put(`/training/courses/${id}`, data)
}

export function deleteCourse(id: number) {
  return request.delete(`/training/courses/${id}`)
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

export function getQuestionList(course_id: number, params?: { page?: number; page_size?: number }) {
  return request.get(`/training/courses/${course_id}/questions`, { params })
}

export function createQuestion(course_id: number, data: QuestionCreate) {
  return request.post(`/training/courses/${course_id}/questions`, data)
}

export function updateQuestion(id: number, data: Partial<QuestionCreate>) {
  return request.put(`/training/questions/${id}`, data)
}

export function deleteQuestion(id: number) {
  return request.delete(`/training/questions/${id}`)
}

// =====================================================
// 考试报名
// =====================================================
export function enrollCourse(course_id: number, physician_id: number) {
  return request.post('/training/enroll', null, { params: { course_id, physician_id } })
}

// =====================================================
// 考试
// =====================================================
export function startExam(enrollment_id: number) {
  return request.post(`/training/exams/${enrollment_id}/start`, {})
}

export function submitExam(enrollment_id: number, answers: Record<string, string>) {
  return request.post(`/training/exams/${enrollment_id}/submit`, { answers })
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

export function getScoreList(params?: { page?: number; page_size?: number; course_id?: number; physician_id?: number; passed?: number }) {
  return request.get('/training/results', { params })
}

export function getScoreStatistics(course_id?: number) {
  return request.get('/training/results/statistics', { params: course_id ? { course_id } : undefined })
}
