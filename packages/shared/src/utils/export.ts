/**
 * 通用导出工具（共享实现）：前端生成 CSV 下载（含 BOM 供 Excel 中文识别）。
 * 各 SPA 统一经 `@ywjg/shared/export` 消费（BERNDRG-032）。
 */

/** 转义 CSV 单元格：含逗号/引号/换行时包裹引号，双引号转义；
 *  公式注入防护：首字符为 = + - @ 时前置单引号，防止在 Excel 中被执行 */
export function escapeCell(value: unknown): string {
  const s = value === null || value === undefined ? '' : String(value)
  const guarded = /^[=+\-@]/.test(s) ? `'${s}` : s
  if (/[",\n\r]/.test(guarded)) {
    return `"${guarded.replace(/"/g, '""')}"`
  }
  return guarded
}

/**
 * 导出 CSV 文件
 * @param filename 文件名（无需 .csv 后缀）
 * @param columns 列定义 [{ key, label }]
 * @param rows 数据行（对象数组，取 columns 中的 key）
 */
export function exportToCsv(
  filename: string,
  columns: Array<{ key: string; label: string }>,
  rows: Array<Record<string, unknown>>,
): void {
  const header = columns.map((c) => escapeCell(c.label)).join(',')
  const body = rows.map((row) => columns.map((c) => escapeCell(row[c.key])).join(','))
  const csv = '\uFEFF' + [header, ...body].join('\r\n') // BOM 防 Excel 中文乱码

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${filename}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
