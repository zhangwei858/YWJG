/**
 * ods 数据预览 API（表白名单 + 敏感列脱敏）
 */
import request from '@/utils/request'

export interface PreviewTable {
  table_name: string
  col_count: number
}

export interface PreviewPage {
  total: number
  page: number
  rows: Array<Record<string, unknown>>
}

export function listPreviewTables() {
  return request.get('/preview/tables')
}

export function previewTable(tableName: string, page: number, pageSize: number) {
  return request.get(`/preview/${tableName}`, { params: { page, page_size: pageSize } })
}
