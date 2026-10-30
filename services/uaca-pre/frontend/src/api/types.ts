/**
 * 公共 API 类型（uaca-pre）
 */
/** 通用分页结果（后端 service 层 list_* 返回 {items, total, page, page_size}） */
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

/**
 * 写操作消息响应：后端 success(None, msg) 解包后 data 为 null、message 不透传，
 * 保留可选 message 字段仅为兼容调用方 `res.message || '默认文案'` 的取值写法
 */
export interface MessageResult {
  message?: string
}
