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

/** 导入结果（P1-4 契约对齐：以后端 engine/file_importer.py 实际返回为准——
 * 重复文件整批拒绝时 total/batch_id 缺省，故为可选字段） */
export interface ImportResult {
  status: 'imported' | 'rejected'
  imported: number
  total?: number
  errors: string[]
  batch_id?: number
}

export function listImports(viewDefId?: number): Promise<ImportRecord[]> {
  return request.get<ImportRecord[]>('/imports', {
    params: viewDefId ? { view_def_id: viewDefId } : {},
  })
}

export function uploadImport(viewCode: string, file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return request.post<ImportResult>(`/imports/${viewCode}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
