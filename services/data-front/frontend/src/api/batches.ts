/**
 * 运行监控 API：批次列表/统计/对账/重跑
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export interface BatchRow {
  id: number
  task_type: string
  task_id: number
  task_code: string
  view_def_id: number | null
  view_code: string
  trigger_type: string
  status: string
  rows_scanned: number
  rows_upserted: number
  rows_revoked: number
  started_at: string | null
  finished_at: string | null
  duration_ms: number | null
  error_summary: string | null
}

export interface BatchStats {
  batches: {
    today_total: number
    today_failed: number
    week_total: number
    week_failed: number
  }
  sync_total: number
  sync_enabled: number
  sync_failed: number
  consume_total: number
  consume_enabled: number
  consume_failed: number
}

export interface CheckResult {
  check_type: string
  /** null = 该项本批不可对账（失败/跳过批次、或目标表无唯一键），只回 note */
  passed: boolean | null
  expect_value: string | null
  actual_value: string | null
  diff_detail_json?: string | null
  note?: string | null
}

export function listBatches(params: {
  task_type?: string
  view_def_id?: number
  page?: number
  page_size?: number
}) {
  return request.get<PageResult<BatchRow>>('/batches', { params })
}

export function getBatchStats() {
  return request.get<BatchStats>('/batches/stats')
}

export function getBatchChecks(batchId: number) {
  return request.get<CheckResult[]>(`/batches/${batchId}/checks`)
}

export function runBatchChecks(batchId: number) {
  return request.post<CheckResult[]>(`/batches/${batchId}/check`)
}

export function rerunBatch(batchId: number) {
  return request.post<{ batch_id: number }>(`/batches/${batchId}/rerun`)
}
