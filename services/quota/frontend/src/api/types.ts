/**
 * API 公共类型：跨模块复用的响应结构。
 */

/** 通用分页响应（后端 { total, items } 形状） */
export interface PageResult<T> {
  total: number
  items: T[]
}

/** 带页码信息的分页响应（administration 系接口返回形状的子集） */
export interface PageDetail<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}
