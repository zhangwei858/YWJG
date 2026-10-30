/**
 * 机构管理（共享模块）
 *
 * createInstitutionApi(apiBase)：按各服务 API 前缀创建机构接口实例。
 * createInstitutionStore(api)：机构状态管理 store 工厂，
 * 支持多机构切换，当前机构 ID 持久化到 localStorage。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { createRequest } from '../request'

export interface Institution {
  id: number
  org_code: string
  org_name: string
  org_level: string | null
  org_type: string
  bed_count: number
  contact_phone: string | null
  address: string | null
  logo_url: string | null
  status: number
  user_count?: number
  created_at: string
  updated_at: string
}

export interface InstitutionApi {
  getInstitutions(): Promise<Institution[]>
  getCurrentOrg(): Promise<Institution | null>
}

export function createInstitutionApi(apiBase: string): InstitutionApi {
  const { request } = createRequest(apiBase)

  return {
    getInstitutions: (): Promise<Institution[]> =>
      request.get<Institution[]>('/institutions'),
    getCurrentOrg: (): Promise<Institution | null> =>
      request.get<Institution | null>('/auth/me/org'),
  }
}

const STORAGE_KEY = 'current_org_id'

export function createInstitutionStore(api: InstitutionApi) {
  return defineStore('institution', () => {
    const institutions = ref<Institution[]>([])
    const currentOrg = ref<Institution | null>(null)
    const currentOrgId = ref<number | null>(
      Number(localStorage.getItem(STORAGE_KEY)) || null
    )

    const currentOrgName = computed(() => currentOrg.value?.org_name ?? '')
    const currentOrgLevel = computed(() => currentOrg.value?.org_level ?? '')
    const currentOrgType = computed(() => currentOrg.value?.org_type ?? 'hospital')
    const currentOrgBedCount = computed(() => currentOrg.value?.bed_count ?? 0)
    const currentOrgLogo = computed(() => currentOrg.value?.logo_url ?? null)

    async function fetchInstitutions() {
      try {
        institutions.value = await api.getInstitutions()
      } catch {
        institutions.value = []
      }
    }

    async function fetchCurrentOrg() {
      try {
        const org = await api.getCurrentOrg()
        if (org) {
          currentOrg.value = org
          localStorage.setItem(STORAGE_KEY, String(org.id))
          currentOrgId.value = org.id
        } else if (currentOrgId.value) {
          // getCurrentOrg 失败时，从已加载的 institutions 中通过 localStorage 中的 ID 查找
          const cached = institutions.value.find(i => i.id === currentOrgId.value)
          if (cached) {
            currentOrg.value = cached
          } else {
            currentOrg.value = null
          }
        } else {
          // 没有 org 也没有缓存，默认选中第一个
          if (institutions.value.length > 0) {
            currentOrg.value = institutions.value[0]
            localStorage.setItem(STORAGE_KEY, String(institutions.value[0].id))
            currentOrgId.value = institutions.value[0].id
          } else {
            currentOrg.value = null
          }
        }
      } catch {
        // 降级：从 localStorage + institutions 列表中恢复
        if (currentOrgId.value) {
          const cached = institutions.value.find(i => i.id === currentOrgId.value)
          currentOrg.value = cached ?? null
        } else {
          currentOrg.value = null
        }
      }
    }

    async function selectOrg(orgId: number) {
      currentOrgId.value = orgId
      localStorage.setItem(STORAGE_KEY, String(orgId))
      const org = institutions.value.find(i => i.id === orgId)
      if (org) {
        currentOrg.value = org
      }
      // 刷新页面以重新加载数据
      window.location.reload()
    }

    return {
      institutions,
      currentOrg,
      currentOrgId,
      currentOrgName,
      currentOrgLevel,
      currentOrgType,
      currentOrgBedCount,
      currentOrgLogo,
      fetchInstitutions,
      fetchCurrentOrg,
      selectOrg,
    }
  })
}
