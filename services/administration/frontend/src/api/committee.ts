/**
 * 委员会管理 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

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
  attendees?: Array<Record<string, unknown>>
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

export function getCommittees(params: CommitteeQuery): Promise<PageResult<CommitteeItem>> {
  return request.get<PageResult<CommitteeItem>>('/committees', { params })
}

export function createCommittee(data: CommitteeCreateData): Promise<{ id: number; committee_code: string; committee_name: string }> {
  return request.post<{ id: number; committee_code: string; committee_name: string }>('/committees', data)
}

export function getCommittee(id: number): Promise<CommitteeDetail> {
  return request.get<CommitteeDetail>(`/committees/${id}`)
}

export function getMeetings(committeeId: number, params: MeetingQuery): Promise<PageResult<MeetingItem>> {
  return request.get<PageResult<MeetingItem>>(`/committees/${committeeId}/meetings`, { params })
}

export function createMeeting(committeeId: number, data: MeetingCreateData): Promise<{ id: number; meeting_no: string; status: number; status_name: string }> {
  return request.post<{ id: number; meeting_no: string; status: number; status_name: string }>(
    `/committees/${committeeId}/meetings`,
    data,
  )
}
