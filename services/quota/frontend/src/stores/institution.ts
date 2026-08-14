/**
 * 机构状态管理
 * 支持多机构切换，当前机构 ID 持久化到 localStorage
 */
import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import { getInstitutions, getCurrentOrg, type Institution } from '@/api/institution'

const STORAGE_KEY = 'current_org_id'

export const useInstitutionStore = defineStore('institution', () => {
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
      institutions.value = await getInstitutions()
    } catch {
      institutions.value = []
    }
  }

  async function fetchCurrentOrg() {
    try {
      const org = await getCurrentOrg()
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
