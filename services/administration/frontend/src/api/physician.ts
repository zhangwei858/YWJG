/**
 * 医师 API
 */
import request from '@/utils/request'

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

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export function listPhysicians(params: PhysicianQuery): Promise<PageResult<Physician>> {
  return request.get('/physicians', { params }) as any
}

export function getPhysician(id: number): Promise<PhysicianDetail> {
  return request.get(`/physicians/${id}`) as any
}

export function createPhysician(data: any): Promise<PhysicianDetail> {
  return request.post('/physicians', data) as any
}

export function updatePhysician(id: number, data: any): Promise<PhysicianDetail> {
  return request.put(`/physicians/${id}`, data) as any
}

export function changePhysicianStatus(id: number, new_status: number, reason?: string): Promise<void> {
  return request.patch(`/physicians/${id}/status`, { new_status, reason }) as any
}

export function deletePhysician(id: number): Promise<void> {
  return request.delete(`/physicians/${id}`) as any
}

export function listEducation(physicianId: number): Promise<Education[]> {
  return request.get(`/physicians/${physicianId}/education`) as any
}

export function addEducation(physicianId: number, data: any): Promise<{ id: number }> {
  return request.post(`/physicians/${physicianId}/education`, data) as any
}

export function updateEducation(physicianId: number, eduId: number, data: any): Promise<void> {
  return request.put(`/physicians/${physicianId}/education/${eduId}`, data) as any
}

export function deleteEducation(physicianId: number, eduId: number): Promise<void> {
  return request.delete(`/physicians/${physicianId}/education/${eduId}`) as any
}

export function exportPhysiciansUrl(params: PhysicianQuery): string {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') query.append(k, String(v))
  })
  return `physicians/export?${query.toString()}`
}
