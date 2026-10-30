/**
 * 通用导出工具：前端生成 CSV 下载（含 BOM 供 Excel 中文识别）
 * 第6期各报表页复用。
 */

/**
 * 转义 CSV 单元格：含逗号/引号/换行时包裹引号，双引号转义；
 * 公式注入防护（OWASP CSV Injection）：以 = + - @ 或制表符/回车开头的内容
 * 前置单引号，防止被 Excel 当公式执行。
 */
function escapeCell(value: unknown): string {
  let s = value === null || value === undefined ? '' : String(value)
  if (s.length > 0) {
    const first = s.charAt(0)
    if (first === '=' || first === '+' || first === '-' || first === '@' || first === '\t' || first === '\r') {
      s = `'${s}`
    }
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
export function exportToCsv<T extends object>(
  filename: string,
  columns: Array<{ key: string; label: string }>,
  rows: T[],
): void {
  const header = columns.map((c) => escapeCell(c.label)).join(',')
  const body = rows.map((row) => columns.map((c) => escapeCell((row as Record<string, unknown>)[c.key])).join(','))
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
