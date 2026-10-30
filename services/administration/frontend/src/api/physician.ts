/**
 * 医师 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export type { PageResult } from './types'

export interface Physician {
  id: number
  physician_code: string
  practitioner_no: string
  name: string
  gender: number
  gender_text?: string
  birth_date?: string
  dept_id?: number
  dept_code?: string
  dept_name?: string
  title_code?: string
  title_name?: string
  practice_category?: string
  practice_scope?: string
  practice_location?: string
  photo_url?: string
  status: number
  status_text?: string
  hire_date?: string
  leave_date?: string
  phone?: string
  created_at?: string
  updated_at?: string
}

export interface PhysicianDetail extends Physician {
  education: Education[]
  title_change_count_this_year: number
}

export interface Education {
  id: number
  physician_id: number
  education_level: string
  school: string
  major?: string
  degree?: string
  start_date?: string
  graduate_date?: string
  is_primary: number
}

export interface PhysicianQuery {
  keyword?: string
  dept_id?: number
  title_code?: string
  status?: number
  page: number
  page_size: number
}

/** 教育经历创建/更新参数（对应后端 EducationCreate/EducationUpdate） */
export interface EducationFormData {
  education_level: string
  school: string
  major?: string
  degree?: string
  start_date?: string
  graduate_date?: string
  is_primary?: number
}

/** 医师创建参数（对应后端 PhysicianCreate，前端提交字段子集） */
export interface PhysicianCreateData {
  practitioner_no: string
  name: string
  gender: number
  birth_date?: string
  dept_id: number
  title_code?: string
  title_name?: string
  practice_category?: string
  practice_scope?: string
  practice_location?: string
  photo_url?: string
  hire_date: string
  phone?: string
  id_card?: string
  physician_code?: string
  education?: EducationFormData[]
}

/** 医师更新参数（对应后端 PhysicianUpdate，字段全部可选） */
export interface PhysicianUpdateData {
  name?: string
  gender?: number
  birth_date?: string
  dept_id?: number
  title_code?: string
  title_name?: string
  practice_category?: string
  practice_scope?: string
  practice_location?: string
  photo_url?: string
  hire_date?: string
  phone?: string
  id_card?: string
}

export function listPhysicians(params: PhysicianQuery): Promise<PageResult<Physician>> {
  return request.get<PageResult<Physician>>('/physicians', { params })
}

export function getPhysician(id: number): Promise<PhysicianDetail> {
  return request.get<PhysicianDetail>(`/physicians/${id}`)
}

export function createPhysician(data: PhysicianCreateData): Promise<PhysicianDetail> {
  return request.post<PhysicianDetail>('/physicians', data)
}

export function updatePhysician(id: number, data: PhysicianUpdateData): Promise<PhysicianDetail> {
  return request.put<PhysicianDetail>(`/physicians/${id}`, data)
}

export function changePhysicianStatus(id: number, new_status: number, reason?: string): Promise<void> {
  return request.patch<void>(`/physicians/${id}/status`, { new_status, reason })
}

export function deletePhysician(id: number): Promise<void> {
  return request.delete<void>(`/physicians/${id}`)
}

export function listEducation(physicianId: number): Promise<Education[]> {
  return request.get<Education[]>(`/physicians/${physicianId}/education`)
}

export function addEducation(physicianId: number, data: EducationFormData): Promise<{ id: number }> {
  return request.post<{ id: number }>(`/physicians/${physicianId}/education`, data)
}

export function updateEducation(physicianId: number, eduId: number, data: EducationFormData): Promise<void> {
  return request.put<void>(`/physicians/${physicianId}/education/${eduId}`, data)
}

export function deleteEducation(physicianId: number, eduId: number): Promise<void> {
  return request.delete<void>(`/physicians/${physicianId}/education/${eduId}`)
}

export function exportPhysiciansUrl(params: PhysicianQuery): string {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') query.append(k, String(v))
  })
  return `physicians/export?${query.toString()}`
}
