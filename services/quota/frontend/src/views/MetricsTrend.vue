<template>
  <div class="metrics-dashboard-page">
    <!-- 筛选区 -->
    <el-card shadow="never">
      <el-form :inline="true" class="filter-form">
        <el-form-item label="科室">
          <el-select v-model="selectedDept" placeholder="全部科室" clearable filterable style="width:160px" @change="loadDashboard">
            <el-option v-for="d in deptList" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="loadDashboard">查询</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- KPI 卡片 -->
    <el-row :gutter="16" v-loading="loading">
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card kpi-green">
          <div class="kpi-inner">
            <div class="kpi-icon"><el-icon :size="24"><Check /></el-icon></div>
            <div class="kpi-info">
              <div class="kpi-value">{{ dashboard?.compliant_count ?? 0 }}</div>
              <div class="kpi-label">达标</div>
            </div>
          </div>
          <div class="kpi-sub">共 {{ dashboard?.total_metrics ?? 0 }} 项指标</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card kpi-orange">
          <div class="kpi-inner">
            <div class="kpi-icon"><el-icon :size="24"><Warning /></el-icon></div>
            <div class="kpi-info">
              <div class="kpi-value">{{ dashboard?.warning_count ?? 0 }}</div>
              <div class="kpi-label">预警</div>
            </div>
          </div>
          <div class="kpi-sub">需关注改进</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card kpi-red">
          <div class="kpi-inner">
            <div class="kpi-icon"><el-icon :size="24"><Close /></el-icon></div>
            <div class="kpi-info">
              <div class="kpi-value">{{ dashboard?.noncompliant_count ?? 0 }}</div>
              <div class="kpi-label">不达标</div>
            </div>
          </div>
          <div class="kpi-sub">需重点整改</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card kpi-blue">
          <div class="kpi-inner">
            <div class="kpi-icon"><el-icon :size="24"><DataBoard /></el-icon></div>
            <div class="kpi-info">
              <div class="kpi-value">{{ complianceRate }}%</div>
              <div class="kpi-label">达标率</div>
            </div>
          </div>
          <div class="kpi-sub">当前周期</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 指标明细表 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <span class="card-header">指标明细 — {{ dashboard?.dept_name ?? '全院' }}</span>
      </template>
      <el-table v-loading="loading" :data="dashboard?.items ?? []" stripe border size="small" empty-text="暂无数据">
        <el-table-column prop="metric_code" label="编码" width="130">
          <template #default="{ row }">
            <el-tag size="small" type="info" effect="plain">{{ row.metric_code }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="metric_name" label="指标名称" min-width="140" show-overflow-tooltip />
        <el-table-column prop="category_name" label="分类" width="70" align="center">
          <template #default="{ row }">
            <el-tag :type="categoryTagType(row.category)" size="small">{{ row.category_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="actual_value" label="当前值" width="100" align="right">
          <template #default="{ row }">
            <span :style="{ color: statusColor(row.status), fontWeight: 600 }">
              {{ row.actual_value ?? '-' }}
            </span>
            <span v-if="row.unit" style="color:#94a3b8;font-size:11px;margin-left:2px">{{ row.unit }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="target_value" label="目标值" width="90" align="right">
          <template #default="{ row }">
            <span>{{ row.target_value ?? '-' }}</span>
            <span v-if="row.unit" style="color:#94a3b8;font-size:11px;margin-left:2px">{{ row.unit }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="direction" label="导向" width="75" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.direction === '越高越好' ? 'success' : row.direction === '越低越好' ? 'warning' : 'info'">
              {{ row.direction }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status_text" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="report_period" label="周期" width="90" align="center">
          <template #default="{ row }">
            <span v-if="row.report_period">{{ formatPeriod(row.report_period) }}</span>
            <span v-else style="color:#94a3b8">-</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Check, Warning, Close, DataBoard } from '@element-plus/icons-vue'
import { getDashboard, type DashboardResult } from '@/api/metrics'
import { listDepartmentsFlat } from '@/api/department'

const loading = ref(false)
const dashboard = ref<DashboardResult | null>(null)
const selectedDept = ref<number | null>(null)
const deptList = ref<any[]>([])

const complianceRate = computed(() => {
  if (!dashboard.value) return 0
  const total = dashboard.value.total_metrics
  if (!total) return 0
  return Math.round((dashboard.value.compliant_count / total) * 100)
})

function categoryTagType(cat: string) {
  const map: Record<string, string> = {
    效率: 'primary', 质量: 'success', 安全: 'danger',
    药事: 'warning', 护理: 'info', 服务: '',
  }
  return map[cat] || ''
}

function statusTagType(status: string) {
  if (status === 'compliant') return 'success'
  if (status === 'warning') return 'warning'
  if (status === 'noncompliant') return 'danger'
  return 'info'
}

function statusColor(status: string) {
  if (status === 'compliant') return '#10b981'
  if (status === 'warning') return '#f59e0b'
  if (status === 'noncompliant') return '#ef4444'
  return '#94a3b8'
}

function formatPeriod(period: string) {
  if (!period) return ''
  if (period.length === 8) {
    const y = period.slice(0, 4)
    const m = period.slice(4, 6)
    return `${y}.${m}`
  }
  return period
}

async function loadDashboard() {
  loading.value = true
  try {
    dashboard.value = await getDashboard(selectedDept.value ?? undefined)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const res = await listDepartmentsFlat()
    deptList.value = res || []
  } catch { /* ignore */ }
  await loadDashboard()
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-form { display: flex; align-items: center; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.kpi-card { border-radius: 10px; overflow: hidden; transition: transform 0.2s; cursor: default; }
.kpi-card:hover { transform: translateY(-2px); }
.kpi-inner { display: flex; align-items: center; gap: 12px; }
.kpi-icon {
  width: 44px; height: 44px; border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.kpi-green .kpi-icon { background: rgba(16,185,129,0.12); color: #10b981; }
.kpi-orange .kpi-icon { background: rgba(245,158,11,0.12); color: #f59e0b; }
.kpi-red .kpi-icon { background: rgba(239,68,68,0.12); color: #ef4444; }
.kpi-blue .kpi-icon { background: rgba(59,130,246,0.12); color: #3b82f6; }
.kpi-info { flex: 1; min-width: 0; }
.kpi-value { font-size: 28px; font-weight: 700; line-height: 1.2; color: #1e293b; }
.kpi-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.kpi-sub { font-size: 11px; color: #cbd5e1; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f1f5f9; }
</style>
