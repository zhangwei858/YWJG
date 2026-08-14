/**
 * 医务管理模块 API
 * 融合 hospital-quality-platform 的 medical-admin 模块
 */
import request from '@/utils/request'

export interface FunctionGroup {
  function_name: string
  sub_function_name: string
  quote?: number
  is_yunnan_first?: boolean
  is_required?: boolean
}

export interface AdminModule {
  id: number
  version: string
  module_index: number
  module_name: string
  module_quote: number
  is_required: number
  functions: FunctionGroup[]
}

export interface MedAdminData {
  stats: {
    totalModules: number
    totalFunctions: number
    totalSubFunctions: number
    yunnanFirst: number
    flagshipModules: number
    safetyModules: number
  }
  flagship: AdminModule[]
  safety: AdminModule[]
}

export interface ModuleActivities {
  moduleName: string
  stats: Array<{ label: string; value: number; color: string; suffix?: string }>
  typeStats: Array<{ type: string; count: number }>
  activities: Array<{
    id: number
    activity_type: string
    title: string
    status: string
    priority: string
    responsible_person: string
    created_date: string
    department_id: number
  }>
}

/** 获取医务管理模块清单 */
export function getMedAdminModules() {
  return request.get<MedAdminData>('/medical-admin')
}

/** 获取模块活动数据 */
export function getModuleActivities(moduleIndex: number, version = 'flagship', deptId?: number) {
  return request.get<ModuleActivities>(
    `/medical-admin/module/${moduleIndex}/activities`,
    { params: { version, dept_id: deptId } }
  )
}
