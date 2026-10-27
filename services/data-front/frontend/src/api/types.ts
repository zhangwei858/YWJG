/**
 * 列表接口契约（DF-025）。
 *
 * data-front 的列表端点此前直接返回裸数组并硬编码 LIMIT：第 N+1 条记录在界面上
 * 永远看不到，也没人知道自己被截断了。后端改为 {total, items}（分页端点再带
 * page/page_size），这里的类型就是那道闸门——vue-tsc 会把仍按数组消费的调用点找出来。
 */
export interface ListResult<T> {
  total: number
  items: T[]
}

export interface PageResult<T> extends ListResult<T> {
  page: number
  page_size: number
}
