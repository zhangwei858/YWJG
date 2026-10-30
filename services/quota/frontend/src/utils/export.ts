/**
 * 通用导出工具：前端生成 CSV 下载（含 BOM 供 Excel 中文识别）
 * 第6期各报表页复用。
 */

/** 公式注入危险前缀：= + - @ 开头时 Excel/Numbers 会当公式执行 */
const FORMULA_PREFIX_RE = /^[=+\-@\t\r]/

/** 转义 CSV 单元格：公式注入防护（危险前缀插单引号），含逗号/引号/换行时包裹引号 */
function escapeCell(value: unknown): string {
  let s = value === null || value === undefined ? '' : String(value)
  // 公式注入防护：先于引号包裹处理，避免 =xxx,yyy 被引号包裹后仍以 = 开头入格
  if (s && FORMULA_PREFIX_RE.test(s)) {
    s = `'${s}`
  }
  if (/[",\n\r]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`
  }
  return s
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
