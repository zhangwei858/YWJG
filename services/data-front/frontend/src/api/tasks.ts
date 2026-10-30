/**
 * 跑批调度中心 API：同步任务（HIS→datafront）+ 消费任务（datafront→各服务）
 */
import request from '@/utils/request'
import type { MessageResult } from './types'

export interface SyncTask {
  id: number
  task_code: string
  view_def_id: number
  view_code: string
  view_name: string
  view_status: string
  target_table: string
  cron_expr: string
  enabled: number
  batch_size: number
  max_rows_per_run: number
  overlap_policy: string
  priority: number
  last_status: string | null
  last_run_at: string | null
  last_batch_id: number | null
  next_run_at?: string | null
}

export interface SyncTaskPayload {
  cron_expr: string
  enabled: number
  batch_size: number
  max_rows_per_run: number
  overlap_policy: string
  priority: number
}

export interface ConsumeTask {
  id: number
  task_code: string
  task_name: string
  consumer_service: string
  cron_expr: string
  enabled: number
  depends_on_task_code: string
  trigger_requested: number
  last_status: string | null
  last_run_at: string | null
  last_message: string | null
}

export interface ConsumeTaskPayload {
  cron_expr: string
  enabled: number
  depends_on_task_code?: string
}

export function listSyncTasks(): Promise<SyncTask[]> {
  return request.get<SyncTask[]>('/tasks/sync')
}

export function updateSyncTask(id: number, data: SyncTaskPayload): Promise<MessageResult> {
  return request.put<MessageResult>(`/tasks/sync/${id}`, data)
}

export function runSyncNow(id: number): Promise<MessageResult> {
  return request.post<MessageResult>(`/tasks/sync/${id}/run`)
}

export function reloadScheduler(): Promise<MessageResult> {
  return request.post<MessageResult>('/tasks/scheduler/reload')
}

export function listConsumeTasks(consumerService?: string): Promise<ConsumeTask[]> {
  return request.get<ConsumeTask[]>('/tasks/consume', {
    params: consumerService ? { consumer_service: consumerService } : {},
  })
}

export function updateConsumeTask(id: number, data: ConsumeTaskPayload): Promise<MessageResult> {
  return request.put<MessageResult>(`/tasks/consume/${id}`, data)
}

export function triggerConsumeTask(id: number): Promise<MessageResult> {
  return request.post<MessageResult>(`/tasks/consume/${id}/trigger`)
}
