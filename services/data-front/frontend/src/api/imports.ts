/**
 * 绩效回传文件导入 API（CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv）
 */
import request from '@/utils/request'
import type { PageResult } from './types'

export interface ImportRecord {
  id: number
  view_def_id: number
  view_code: string
  view_name: string
  file_name: string
  status: string
  error_msg: string | null
  batch_id: number | null
  created_at: string
}

export interface ImportResult {
  status: string
  total_rows: number
  inserted: number
  error_rows: number
  errors: string[]
  batch_id?: number
}

export function listImports(params: { viewDefId?: number; page?: number; page_size?: number } = {}) {
  return request.get<PageResult<ImportRecord>>('/imports', {
    params: {
      view_def_id: params.viewDefId,
      page: params.page,
      page_size: params.page_size,
    },
  })
}

export function uploadImport(viewCode: string, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request.post<ImportResult>(`/imports/${viewCode}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
