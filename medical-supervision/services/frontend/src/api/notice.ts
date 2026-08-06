/**
 * 通知公告 API
 * 对应设计稿第4轮 §三 通知公告 API
 */
import request from '@/utils/request'

/** 通知列表项 */
export interface Notice {
  id: number
  title: string
  notice_type: string
  notice_type_name: string
  target_scope: string
  target_scope_name: string
  status: number
  status_name: string
  published_at: string | null
  expire_date: string | null
  read_count: number
  publisher_name: string
  created_at: string
}

/** 通知详情 */
export interface NoticeDetail extends Notice {
  content: string
  target_dept_ids: number[]
  target_role_codes: string[]
  publisher_id: number | null
}

/** 已阅读者 */
export interface NoticeReader {
  user_id: number
  real_name: string
  read_at: string | null
}

/** 已阅统计 */
export interface NoticeReadStats {
  notice_id: number
  read_count: number
  readers: NoticeReader[]
}

/** 通知创建参数 */
export interface NoticeCreateData {
  title: string
  content: string
  notice_type: 'general' | 'urgent' | 'policy' | 'red_header'
  target_scope: 'all' | 'department' | 'role'
  target_dept_ids?: number[]
  target_role_codes?: string[]
  expire_date?: string
  publish: number  // 1=立即发布 0=保存草稿
}

/** 通知查询参数 */
export interface NoticeQuery {
  page?: number
  page_size?: number
  notice_type?: string
  status?: number
  keyword?: string
}

/** 通知列表 */
export function getNotices(params: NoticeQuery) {
  return request.get('/notices', { params })
}

/** 创建通知 */
export function createNotice(data: NoticeCreateData) {
  return request.post('/notices', data)
}

/** 通知详情 */
export function getNotice(id: number) {
  return request.get(`/notices/${id}`)
}

/** 标记已阅 */
export function markNoticeRead(id: number) {
  return request.post(`/notices/${id}/read`)
}

/** 已阅统计 */
export function getNoticeReadStats(id: number) {
  return request.get(`/notices/${id}/read-stats`)
}

/** 撤回通知 */
export function revokeNotice(id: number) {
  return request.delete(`/notices/${id}`)
}
