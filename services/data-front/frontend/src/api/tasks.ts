/**
 * 跑批调度中心 API：同步任务（HIS→datafront）+ 消费任务（datafront→各服务）
 */
import request from '@/utils/request'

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

export function listSyncTasks() {
  return request.get('/tasks/sync')
}

export function updateSyncTask(id: number, data: SyncTaskPayload) {
  return request.put(`/tasks/sync/${id}`, data)
}

export function runSyncNow(id: number) {
  return request.post(`/tasks/sync/${id}/run`)
}

export function reloadScheduler() {
  return request.post('/tasks/scheduler/reload')
}

export function listConsumeTasks(consumerService?: string) {
  return request.get('/tasks/consume', {
    params: consumerService ? { consumer_service: consumerService } : {},
  })
}

export function updateConsumeTask(id: number, data: ConsumeTaskPayload) {
  return request.put(`/tasks/consume/${id}`, data)
}

export function triggerConsumeTask(id: number) {
  return request.post(`/tasks/consume/${id}/trigger`)
}
