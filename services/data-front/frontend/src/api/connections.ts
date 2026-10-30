/**
 * 源库连接管理 API
 */
import request from '@/utils/request'
import type { MessageResult } from './types'

export interface SourceConnection {
  id: number
  conn_name: string
  db_type: string
  host: string
  port: number
  service_name: string
  username: string
  status: number
  last_test_ok: number | null
  last_test_msg: string | null
  last_test_at: string | null
  created_at: string
}

export interface ConnectionPayload {
  conn_name: string
  db_type: string
  host: string
  port: number
  service_name: string
  username: string
  /** 新建必填；更新留空 = 不改密码 */
  password?: string
  status: number
}

/** 连接测试响应（data={ok,message}，message 为后端探测结果描述） */
export interface TestConnectionResult {
  ok: boolean
  message: string
}

export function listConnections(): Promise<SourceConnection[]> {
  return request.get<SourceConnection[]>('/connections')
}

export function createConnection(data: ConnectionPayload): Promise<MessageResult> {
  return request.post<MessageResult>('/connections', data)
}

export function updateConnection(id: number, data: ConnectionPayload): Promise<MessageResult> {
  return request.put<MessageResult>(`/connections/${id}`, data)
}

export function deleteConnection(id: number): Promise<MessageResult> {
  return request.delete<MessageResult>(`/connections/${id}`)
}

export function testConnection(id: number): Promise<TestConnectionResult> {
  return request.post<TestConnectionResult>(`/connections/${id}/test`)
}
