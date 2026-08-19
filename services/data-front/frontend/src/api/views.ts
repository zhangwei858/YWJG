/**
 * 视图对接配置 API（含 TEMP 同名直通的元数据发现/试跑/DDL 生成）
 */
import request from '@/utils/request'

export interface ViewDef {
  id: number
  view_code: string
  view_name: string
  category: string | null
  sync_mode: string
  uniq_field: string | null
  relation_field: string | null
  watermark_field: string | null
  target_table: string
  status: string
  doc_ref: string | null
  remark: string | null
  source_conn_id?: number | null
  source_object?: string
  source_conn_name?: string | null
  field_count?: number
  watermark_value?: string | null
  watermark_at?: string | null
}

export interface FieldMap {
  id?: number
  seq: number
  source_field: string
  source_type_raw: string | null
  target_column: string
  target_type: string | null
  transform_type: string
  required_yn: number
  pk_yn: number
  remark: string | null
}

export interface ViewDetail {
  view: ViewDef
  fields: FieldMap[]
  watermark: { watermark_value: string; watermark_at: string; last_batch_id: number } | null
}

export interface ViewUpdatePayload {
  source_conn_id?: number | null
  source_object?: string
  sync_mode?: string
  uniq_field?: string
  relation_field?: string
  watermark_field?: string
  status?: string
  remark?: string
}

export function listViews(status?: string) {
  return request.get('/views', { params: status ? { status } : {} })
}

export function getView(id: number) {
  return request.get(`/views/${id}`)
}

export function updateView(id: number, data: ViewUpdatePayload) {
  return request.put(`/views/${id}`, data)
}

/** TEMP：源库元数据发现 → 同名直通生成映射 */
export function discoverFields(id: number) {
  return request.post(`/views/${id}/discover`)
}

export function getViewFields(id: number) {
  return request.get(`/views/${id}/fields`)
}

export function replaceViewFields(id: number, maps: FieldMap[]) {
  return request.post(`/views/${id}/fields`, maps)
}

/** 试跑：拉取源前 N 行 + 空值率（只读不写） */
export function previewRun(id: number, limit = 100) {
  return request.post(`/views/${id}/preview-run`, null, { params: { limit } })
}

/** TEMP：按字段映射生成 ods 建表 DDL 草稿 */
export function generateDdl(id: number) {
  return request.post(`/views/${id}/generate-ddl`)
}
