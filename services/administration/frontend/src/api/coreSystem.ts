/**
 * 核心制度执行管理 API
 */
import request from '@/utils/request'
import type { PageResult } from './types'

/** 核心制度配置 */
export interface CoreSystem {
  id: number
  system_code: string
  system_name: string
  category: string
  check_frequency: string
  requirement: string
  sort_order: number
  is_active: boolean
  description: string
  exec_count: number
  avg_completion: number
}

/** 执行记录 */
export interface CoreSystemExec {
  id: number
  config_id: number
  system_name: string
  system_code: string
  dept_id: number
  dept_name: string
  executor_id: number | null
  executor_name: string
  exec_date: string | null
  exec_content: string
  related_case_no: string
  completion_rate: number
  check_result: number
  check_comment: string
  check_date: string | null
  created_at: string | null
}

/** 类别统计 */
export interface CoreSystemStats {
  category: string
  system_count: number
  avg_completion: number
}

/** 执行记录查询参数 */
export interface CoreSystemExecQuery {
  page?: number
  page_size?: number
  config_id?: number
  dept_id?: number
  start_date?: string
  end_date?: string
}

/** 创建执行记录请求 */
export interface CoreSystemExecCreate {
  config_id: number
  dept_id?: number
  exec_date: string
  executor_id?: number
  completion_rate: number
  issues?: string
  remark?: string
}

/** 执行记录创建结果 */
export interface CoreSystemExecCreated {
  exec_id: number
  config_id: number
  exec_date: string | null
  check_result: number
  completion_rate: number
  created_at: string | null
}

/** 核心制度列表 */
export function getCoreSystems(): Promise<CoreSystem[]> {
  return request.get<CoreSystem[]>('/core-systems')
}

/** 按类别统计 */
export function getCoreSystemsStats(): Promise<CoreSystemStats[]> {
  return request.get<CoreSystemStats[]>('/core-systems/stats')
}

/** 执行记录列表 */
export function getCoreSystemExecutions(params: CoreSystemExecQuery): Promise<PageResult<CoreSystemExec>> {
  return request.get<PageResult<CoreSystemExec>>('/core-systems/executions', { params })
}

/** 创建执行记录 */
export function createCoreSystemExecution(data: CoreSystemExecCreate): Promise<CoreSystemExecCreated> {
  return request.post<CoreSystemExecCreated>('/core-systems/executions', data)
}
