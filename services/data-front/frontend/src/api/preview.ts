/**
 * ods 数据预览 API（表白名单 + 列投影 + 敏感列脱敏）
 */
import request from '@/utils/request'

export interface PreviewTable {
  table_name: string
  col_count: number
}

export interface PreviewPage {
  total: number
  page: number
  page_size: number
  rows: Array<Record<string, unknown>>
  /** 服务端实际投影的列（DF-019：单页最多 80 列） */
  columns: string[]
  total_columns: number
  columns_truncated: boolean
}

/** 与后端 PREVIEW_MAX_OFFSET 对齐：预览最多翻到第 10000 行 */
export const PREVIEW_MAX_OFFSET = 10000

export function listPreviewTables() {
  return request.get<PreviewTable[]>('/preview/tables')
}

export function previewTable(tableName: string, page: number, pageSize: number) {
  return request.get<PreviewPage>(`/preview/${tableName}`, {
    params: { page, page_size: pageSize },
  })
}
