/**
 * ECharts 统一配置工具（task-015 风格迁移）
 */

/** 统一色板 */
export const CHART_COLORS = [
  '#5b6ef5', '#06b6d4', '#10b981', '#f59e0b',
  '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899',
]

/** 公共坐标轴样式 */
export function axisBase(): {
  splitLine?: { lineStyle: { color: string } }
  axisLine?: { lineStyle: { color: string } }
  axisLabel?: { color: string }
} {
  return {
    splitLine: { lineStyle: { color: '#f1f5f9' } },
    axisLine: { lineStyle: { color: '#e2e8f0' } },
    axisLabel: { color: '#64748b' },
  }
}

/** 垂直渐变 colorStops 对象 */
export function gradientBar(colorA: string, colorB: string): {
  type: 'linear'
  x: number
  y: number
  x2: number
  y2: number
  colorStops: { offset: number; color: string }[]
} {
  return {
    type: 'linear',
    x: 0, y: 1, x2: 0, y2: 0,
    colorStops: [
      { offset: 0, color: colorA },
      { offset: 1, color: colorB },
    ],
  }
}

/** 环形饼图 series 工厂 */
export function ringPie(
  data: Array<{ name: string; value: number }>,
  center: [string, string] = ['50%', '42%'],
): Record<string, unknown> {
  return {
    type: 'pie',
    radius: ['42%', '68%'],
    center,
    itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
    data,
  }
}

/** 平滑折线 series 工厂（接收 data 参数） */
export function smoothLine(data?: Array<number | null>): Record<string, unknown> {
  return {
    type: 'line',
    smooth: true,
    lineStyle: { width: 2.5 },
    symbolSize: 6,
    data,
  }
}
