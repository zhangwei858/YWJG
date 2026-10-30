<template>
  <div class="drg-query">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>DRG 查询</span>
          <div class="header-actions">
            <el-input
              v-model="searchQuery"
              placeholder="搜索病案号/患者姓名"
              clearable
              style="width: 220px"
              @keyup.enter="handleQuery"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="出院开始"
              end-placeholder="出院结束"
              value-format="YYYY-MM-DD"
              size="small"
              style="width: 240px"
            />
            <el-button type="primary" size="small" @click="handleQuery">查询</el-button>
            <el-button size="small" @click="resetQuery">重置</el-button>
          </div>
        </div>
      </template>

      <!-- 统计概览：全院口径（BERNDRG-015/021：改前四张卡都由本页 tableData 汇总，
           却挂着"总费用/平均住院日"这类全局文案；改后走 GET /drg/statistics） -->
      <el-row :gutter="12" class="mt-2">
        <el-col :span="6" v-for="stat in overviewStats" :key="stat.label">
          <el-card shadow="hover" class="stat-mini-card">
            <div class="stat-mini-label">{{ stat.label }}</div>
            <div class="stat-mini-value">{{ stat.value }}</div>
          </el-card>
        </el-col>
      </el-row>
      <div v-if="missingHint" class="missing-hint">{{ missingHint }}</div>
    </el-card>

    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>DRG 明细列表</span>
          <el-button type="primary" size="small" :icon="Download" @click="handleExport">导出本页</el-button>
        </div>
      </template>
      <el-table :data="tableData" stripe v-loading="loading" size="small" style="width: 100%">
        <el-table-column prop="patient_no" label="病案号" width="130" />
        <el-table-column prop="patient_name" label="患者姓名" width="100" />
        <el-table-column prop="gender" label="性别" width="60" align="center" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="drg_code" label="DRG编码" width="120" />
        <el-table-column prop="drg_name" label="DRG名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="anomaly_type_name" label="异常类型" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="row.severity >= 3 ? 'danger' : row.severity === 2 ? 'warning' : 'info'" size="small">
              {{ row.anomaly_type_name }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status_name" label="状态" width="90" align="center" />
        <el-table-column prop="los_days" label="住院天数" width="90" align="center" />
        <el-table-column prop="total_cost" label="总费用(元)" width="110" align="right">
          <template #default="{ row }">
            {{ row.total_cost?.toLocaleString() }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="记录时间" width="170" show-overflow-tooltip />
      </el-table>
      <el-pagination
        class="mt-3"
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        small
        layout="total, prev, pager, next"
        @current-change="loadData"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { type Anomaly, getAnomalies } from '@/api/anomaly'
import { getDrgStatistics, type DrgStatistics } from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

const searchQuery = ref('')
const dateRange = ref<[string, string] | null>(null)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 表格数据
const tableData = ref<Anomaly[]>([])
// 概览卡：全院口径接口 + 全院待处理异常计数（BERNDRG-015/021）
const stats = ref<DrgStatistics | null>(null)
const pendingCount = ref<number | null>(null)

const overviewStats = computed(() => [
  { label: '病案总数（全院）', value: stats.value?.case_count?.toLocaleString() ?? '-' },
  { label: '总费用（元，全院）', value: stats.value?.total_cost?.toLocaleString() ?? '-' },
  { label: '平均住院日（全院）', value: stats.value?.avg_los != null ? `${stats.value.avg_los.toFixed(1)} 天` : '-' },
  { label: '待处理异常（全院）', value: pendingCount.value?.toLocaleString() ?? '-' },
])

// BERNDRG-014：后端已把清洗不掉的脏值如实计数，前端必须显出来，不能让均值看起来像干净数据
const missingHint = computed(() => {
  const s = stats.value
  if (!s) return ''
  const parts: string[] = []
  if (s.los_missing > 0) parts.push(`${s.los_missing} 例住院日缺失`)
  if (s.cost_missing > 0) parts.push(`${s.cost_missing} 例费用未录入`)
  return parts.length ? `数据质量：全院 ${parts.join('、')}，已按 0 计入分母。概览为全院累计，不随筛选变化。` : '概览为全院累计，不随筛选变化。'
})

/** 列表筛选条件（BERNDRG-016：改前这两个控件的值从未进过请求） */
function listFilters() {
  return {
    keyword: searchQuery.value.trim() || undefined,
    discharge_from: dateRange.value?.[0] || undefined,
    discharge_to: dateRange.value?.[1] || undefined,
  }
}

function handleQuery() {
  page.value = 1
  loadData()
}

function resetQuery() {
  searchQuery.value = ''
  dateRange.value = null
  page.value = 1
  loadData()
}

async function loadData() {
  loading.value = true
  try {
    const res = await getAnomalies({ page: page.value, page_size: pageSize.value, ...listFilters() })
    tableData.value = res?.items || []
    total.value = res?.total || 0
  } finally {
    loading.value = false
  }
}

async function loadOverview() {
  try {
    const [statRes, pendingRes]: any[] = await Promise.all([
      getDrgStatistics(),
      getAnomalies({ status: 0, page: 1, page_size: 1 }),
    ])
    stats.value = statRes?.statistics ?? null
    pendingCount.value = pendingRes?.total ?? 0
  } catch { /* 拦截器已提示 */ }
}

const exportColumns = [
  { key: 'patient_no', label: '病案号' },
  { key: 'patient_name', label: '患者姓名' },
  { key: 'gender', label: '性别' },
  { key: 'dept_name', label: '科室' },
  { key: 'drg_code', label: 'DRG编码' },
  { key: 'drg_name', label: 'DRG名称' },
  { key: 'anomaly_type_name', label: '异常类型' },
  { key: 'status_name', label: '状态' },
  { key: 'los_days', label: '住院天数' },
  { key: 'total_cost', label: '总费用(元)' },
  { key: 'created_at', label: '记录时间' },
]

function handleExport() {
  // 后端无全量异常导出接口，这里只导出本页并在文件名上写明，避免"导出=全量"的误解
  exportToCsv(`DRG明细_本页第${page.value}页`, exportColumns, tableData.value)
}

onMounted(() => {
  loadData()
  loadOverview()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.stat-mini-card {
  cursor: default;
  text-align: center;
  padding: 12px;
}
.stat-mini-label {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}
.stat-mini-value {
  font-size: 22px;
  font-weight: 700;
  color: #1A73E8;
}
.missing-hint {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 8px;
}
.weight-high {
  color: #FF4D4F;
  font-weight: 600;
}
</style>
