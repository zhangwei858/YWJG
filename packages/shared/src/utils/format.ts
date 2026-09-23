/**
 * 格式化工具（共享模块）
 */
import dayjs from 'dayjs'

export function formatDateTime(val: string | Date | null | undefined): string {
  if (!val) return '-'
  return dayjs(val).format('YYYY-MM-DD HH:mm:ss')
}

export function formatDate(val: string | Date | null | undefined): string {
  if (!val) return '-'
  return dayjs(val).format('YYYY-MM-DD')
}

export function genderText(gender: number | undefined): string {
  if (gender === 1) return '男'
  if (gender === 2) return '女'
  return '-'
}

export function physicianStatusText(status: number | undefined): string {
  const map: Record<number, string> = {
    1: '在职',
    2: '离职',
    3: '休假',
    4: '停职',
  }
  return map[status || 0] || '-'
}

export function physicianStatusType(status: number | undefined): string {
  const map: Record<number, string> = {
    1: 'success',
    2: 'info',
    3: 'warning',
    4: 'danger',
  }
  return map[status || 0] || 'info'
}
