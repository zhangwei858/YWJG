/**
 * API 公共类型
 */

/** 通用分页响应结构（与后端 success(分页结果) 解包后一致） */
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}
