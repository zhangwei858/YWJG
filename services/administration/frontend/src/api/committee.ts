/**
 * 委员会管理 API
 */
import request from '@/utils/request'

export interface CommitteeCreateData {
  committee_code: string
  committee_name: string
  committee_type: string
  description?: string
  chair_id?: number
  meeting_cycle: string
  quorum_count: number
}

export interface CommitteeQuery {
  page?: number
  page_size?: number
  committee_type?: string
  keyword?: string
}

export interface CommitteeItem {
  id: number
  committee_code: string
  committee_name: string
  committee_type: string
  chair_name: string
  status: number
  status_name: string
  created_at: string
}

export interface CommitteeDetail extends CommitteeItem {
  description: string
  chair_id: number
  meeting_cycle: string
  quorum_count: number
}

export interface MeetingQuery {
  page?: number
  page_size?: number
  meeting_type?: string
  keyword?: string
}

export interface MeetingItem {
  id: number
  meeting_no: string
  title: string
  meeting_date: string
  meeting_type: string
  meeting_type_name: string
  location: string
  agenda: string
  decisions: string
  meeting_status: number
  meeting_status_name: string
  creator_name: string
  created_at: string
  committee_id: number
  committee_name: string
}

export interface MeetingCreateData {
  meeting_no: string
  title: string
  meeting_date: string
  meeting_type: string
  location?: string
  attendees?: any[]
  agenda?: string
  minutes?: string
  decisions?: string
}

export const COMMITTEE_STATUS_MAP: Record<number, { label: string; type: 'success' | 'danger' }> = {
  0: { label: '停用', type: 'danger' },
  1: { label: '启用', type: 'success' },
}

export const MEETING_STATUS_MAP: Record<number, { label: string; type: 'info' | 'success' | 'warning' }> = {
  0: { label: '草稿', type: 'info' },
  1: { label: '已发布', type: 'success' },
  2: { label: '已归档', type: 'warning' },
}

export const MEETING_TYPE_MAP: Record<string, string> = {
  regular: '定期',
  special: '临时',
}

export function getCommittees(params: CommitteeQuery) {
  return request.get('/committees', { params })
}

export function createCommittee(data: CommitteeCreateData) {
  return request.post('/committees', data)
}

export function getCommittee(id: number) {
  return request.get(`/committees/${id}`)
}

export function getMeetings(committeeId: number, params: MeetingQuery) {
  return request.get(`/committees/${committeeId}/meetings`, { params })
}

export function createMeeting(committeeId: number, data: MeetingCreateData) {
  return request.post(`/committees/${committeeId}/meetings`, data)
}
