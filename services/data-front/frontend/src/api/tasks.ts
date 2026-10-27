/**
 * 跑批调度中心 API：同步任务（HIS→datafront）+ 消费任务（datafront→各服务）
 */
import request from '@/utils/request'
import type { ListResult } from './types'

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
  return request.get<ListResult<SyncTask>>('/tasks/sync')
}

/** cron 非法、未能注册进调度器的任务（DF-007：改前重载一律报"成功"） */
export interface CronFailure {
  task_code: string
  error: string
}

/** 任务更新与调度器重载共用同一份回执，前端只写一个渲染分支 */
export interface ScheduleResult {
  registered: number
  failed: CronFailure[]
}

export function updateSyncTask(id: number, data: SyncTaskPayload) {
  return request.put<ScheduleResult>(`/tasks/sync/${id}`, data)
}

/** 手动触发：后端先落一条 queued 批次再后台执行，返回的 batch_id 可直接跳监控 */
export function runSyncNow(id: number) {
  return request.post<{ batch_id: number }>(`/tasks/sync/${id}/run`)
}

export function reloadScheduler() {
  return request.post<ScheduleResult>('/tasks/scheduler/reload')
}

export function listConsumeTasks(consumerService?: string) {
  return request.get<ListResult<ConsumeTask>>('/tasks/consume', {
    params: consumerService ? { consumer_service: consumerService } : {},
  })
}

export function updateConsumeTask(id: number, data: ConsumeTaskPayload) {
  return request.put(`/tasks/consume/${id}`, data)
}

export function triggerConsumeTask(id: number) {
  return request.post(`/tasks/consume/${id}/trigger`)
}
