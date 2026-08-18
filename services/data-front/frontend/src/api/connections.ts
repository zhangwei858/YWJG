/**
 * 源库连接管理 API
 */
import request from '@/utils/request'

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

export function listConnections() {
  return request.get('/connections')
}

export function createConnection(data: ConnectionPayload) {
  return request.post('/connections', data)
}

export function updateConnection(id: number, data: ConnectionPayload) {
  return request.put(`/connections/${id}`, data)
}

export function deleteConnection(id: number) {
  return request.delete(`/connections/${id}`)
}

export function testConnection(id: number) {
  return request.post(`/connections/${id}/test`)
}
