/**
 * 视图对接配置 API（含 TEMP 同名直通的元数据发现/试跑/DDL 生成）
 */
import request from '@/utils/request'
import type { PageResult } from './types'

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

export function listViews(params: { status?: string; page?: number; page_size?: number } = {}) {
  return request.get<PageResult<ViewDef>>('/views', {
    params: {
      status: params.status,
      page: params.page,
      page_size: params.page_size,
    },
  })
}

export function getView(id: number) {
  return request.get<ViewDetail>(`/views/${id}`)
}

export function updateView(id: number, data: ViewUpdatePayload) {
  return request.put<void>(`/views/${id}`, data)
}

/** TEMP：源库元数据发现 → 同名直通生成映射 */
export interface DiscoveredField {
  name: string
  type: string | null
}

export interface DiscoverResult {
  fields: DiscoveredField[]
  /** 落库后的映射列数 */
  mapped: number
  /** 本次新增直通的源字段（DF-014：只补未映射的，人工映射原样保留） */
  added: string[]
  /** 保留下来的人工映射列数 */
  kept: number
  /** 未能直通、需人工处理的源字段及原因 */
  skipped: { source_field: string; reason: string }[]
}

export function discoverFields(id: number) {
  return request.post<DiscoverResult>(`/views/${id}/discover`)
}

export function getViewFields(id: number) {
  return request.get<FieldMap[]>(`/views/${id}/fields`)
}

export function replaceViewFields(id: number, maps: FieldMap[]) {
  return request.post<void>(`/views/${id}/fields`, maps)
}

/** 试跑：拉取源前 N 行 + 空值率（只读不写） */
export interface PreviewResult {
  /** 返回给界面的样例行，后端最多展示 20 行 */
  rows: Record<string, unknown>[]
  /** 实际取样行数（可能大于 rows.length） */
  total: number
  columns: string[]
  null_rate: Record<string, number>
  elapsed_ms: number
}

export function previewRun(id: number, limit = 100) {
  return request.post<PreviewResult>(`/views/${id}/preview-run`, null, { params: { limit } })
}

/** TEMP：按字段映射生成 ods 建表 DDL 草稿 */
export interface DdlResult {
  ddl: string
  ddl_hash: string
  /** true = 与已登记的历史 DDL 逐字相同，本次未重复入账（DF-033） */
  deduped: boolean
  unique_key: string[]
  /** 唯一键来源：库内真实唯一键 / 主键标记 / 幂等字段映射 */
  unique_key_source: string
  existing_unique_key: string[]
  /** 草稿与目标表现实是否一致；false 时草稿不能直接当迁移脚本用 */
  matches_existing: boolean
}

export function generateDdl(id: number) {
  return request.post<DdlResult>(`/views/${id}/generate-ddl`)
}

export interface DdlHistoryRow {
  id: number
  view_def_id: number
  target_table: string
  ddl_hash: string
  status: string
  migration_file: string | null
  applied_at: string | null
  created_at: string
  ddl_content: string
}

/** DDL 生成历史（改前只写不读，登记了等于丢进黑洞） */
export function listDdlHistory(
  id: number,
  params: { page?: number; page_size?: number } = {},
) {
  return request.get<PageResult<DdlHistoryRow>>(`/views/${id}/ddl-history`, { params })
}
