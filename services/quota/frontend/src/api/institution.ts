/**
 * 机构管理 API
 */
import request from '@/utils/request'

export interface Institution {
  id: number
  org_code: string
  org_name: string
  org_level: string | null
  org_type: string
  bed_count: number
  contact_phone: string | null
  address: string | null
  logo_url: string | null
  status: number
  user_count?: number
  created_at: string
  updated_at: string
}

export function getInstitutions(): Promise<Institution[]> {
  return request.get('/institutions') as any
}

export function getCurrentOrg(): Promise<Institution | null> {
  return request.get('/auth/me/org') as any
}
