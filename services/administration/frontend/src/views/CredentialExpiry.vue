<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>资质到期预警</h2>
      <div class="flex gap-sm">
        <el-button :icon="Back" @click="$router.push({ name: 'CredentialList' })">返回列表</el-button>
        <el-button :icon="Refresh" @click="loadData">刷新</el-button>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="16" class="mb-lg">
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <div class="stat-label">已过期</div>
            <div class="stat-value text-danger">{{ stats.expired }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <div class="stat-label">紧急预警（7天内）</div>
            <div class="stat-value text-warning">{{ stats.urgent }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <div class="stat-label">警告预警（30天内）</div>
            <div class="stat-value text-primary">{{ stats.warning }}</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <div class="stat-label">提醒预警（90天内）</div>
            <div class="stat-value text-info">{{ stats.notice }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选 -->
    <el-form :inline="true" class="mb-md">
      <el-form-item label="预警等级">
        <el-select v-model="filterLevel" placeholder="全部" clearable style="width: 180px" @change="loadData">
          <el-option label="全部" :value="undefined" />
          <el-option label="已过期" :value="0" />
          <el-option label="紧急预警（7天内）" :value="1" />
          <el-option label="警告预警（30天内）" :value="2" />
          <el-option label="提醒预警（90天内）" :value="3" />
        </el-select>
      </el-form-item>
    </el-form>

    <!-- 列表 -->
    <el-table :data="alerts" v-loading="loading" border stripe>
      <el-table-column label="医师" min-width="140">
        <template #default="{ row }">
          <div>{{ row.physician_name }}</div>
          <div class="text-muted text-sm">{{ row.physician_code }}</div>
        </template>
      </el-table-column>
      <el-table-column prop="dept_name" label="科室" width="120" />
      <el-table-column label="资质类型" min-width="160">
        <template #default="{ row }">
          <div>{{ typeName(row.credential_type) }}</div>
          <div class="text-muted text-sm" v-if="row.credential_scope">{{ row.credential_scope }}</div>
        </template>
      </el-table-column>
      <el-table-column prop="expiry_date" label="到期日期" width="120" />
      <el-table-column label="剩余天数" width="100" align="center">
        <template #default="{ row }">
          <span :class="daysClass(row.days_remaining)">{{ row.days_remaining }} 天</span>
        </template>
      </el-table-column>
      <el-table-column label="预警等级" width="140" align="center">
        <template #default="{ row }">
          <el-tag :type="alertTagType(row.alert_level)" size="small">{{ row.alert_level_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="effective_date" label="生效日期" width="120" />
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { Back, Refresh } from '@element-plus/icons-vue'
import {
  getExpiryAlerts,
  listCredentialTypes,
  type ExpiryAlert,
  type CredentialType,
} from '@/api/credential'

const loading = ref(false)
const alerts = ref<ExpiryAlert[]>([])
const credentialTypes = ref<CredentialType[]>([])
const filterLevel = ref<number | undefined>(undefined)

const stats = reactive({
  expired: 0,
  urgent: 0,
  warning: 0,
  notice: 0,
})

async function loadData() {
  loading.value = true
  try {
    const res = await getExpiryAlerts(filterLevel.value)
    alerts.value = res.items
    // 计算统计
    const all = filterLevel.value === undefined ? res.items : (await getExpiryAlerts()).items
    stats.expired = all.filter((a: ExpiryAlert) => a.alert_level === 0).length
    stats.urgent = all.filter((a: ExpiryAlert) => a.alert_level === 1).length
    stats.warning = all.filter((a: ExpiryAlert) => a.alert_level === 2).length
    stats.notice = all.filter((a: ExpiryAlert) => a.alert_level === 3).length
  } finally {
    loading.value = false
  }
}

function typeName(code: string): string {
  return credentialTypes.value.find((t) => t.type_code === code)?.type_name || code
}

function daysClass(days: number): string {
  if (days < 0) return 'text-danger'
  if (days <= 7) return 'text-warning'
  if (days <= 30) return 'text-primary'
  return 'text-info'
}

function alertTagType(level: number): '' | 'success' | 'warning' | 'info' | 'danger' {
  switch (level) {
    case 0: return 'danger'
    case 1: return 'warning'
    case 2: return 'warning'
    case 3: return 'info'
    default: return ''
  }
}

onMounted(async () => {
  try {
    credentialTypes.value = await listCredentialTypes()
    await loadData()
  } catch {
    // 请求类异常已由 request 拦截器统一弹出提示，此处静默避免双弹
  }
})
</script>

<style scoped>
.flex-between { display: flex; justify-content: space-between; align-items: center; }
.flex { display: flex; }
.gap-sm { gap: 8px; }
.mb-md { margin-bottom: 16px; }
.mb-lg { margin-bottom: 24px; }
.text-muted { color: #909399; }
.text-sm { font-size: 12px; }
.text-danger { color: #f56c6c; font-weight: 600; }
.text-warning { color: #e6a23c; font-weight: 600; }
.text-primary { color: #409eff; font-weight: 600; }
.text-info { color: #909399; font-weight: 600; }
.stat-card { text-align: center; padding: 8px 0; }
.stat-label { color: #909399; font-size: 13px; margin-bottom: 8px; }
.stat-value { font-size: 28px; }
</style>
