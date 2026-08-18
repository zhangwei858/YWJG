/**
 * 绩效回传文件导入 API（CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv）
 */
import request from '@/utils/request'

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

export function listImports(viewDefId?: number) {
  return request.get('/imports', {
    params: viewDefId ? { view_def_id: viewDefId } : {},
  })
}

export function uploadImport(viewCode: string, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request.post(`/imports/${viewCode}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
