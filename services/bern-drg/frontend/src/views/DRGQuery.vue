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
              @keyup.enter="loadData"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="入院日期"
              end-placeholder="出院日期"
              size="small"
              style="width: 240px"
            />
            <el-button type="primary" size="small" @click="loadData">查询</el-button>
            <el-button size="small" @click="resetQuery">重置</el-button>
          </div>
        </div>
      </template>

      <!-- 统计概览 -->
      <el-row :gutter="12" class="mt-2">
        <el-col :span="6" v-for="stat in overviewStats" :key="stat.label">
          <el-card shadow="hover" class="stat-mini-card">
            <div class="stat-mini-label">{{ stat.label }}</div>
            <div class="stat-mini-value">{{ stat.value }}</div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>DRG 明细列表</span>
          <el-button type="primary" size="small" :icon="Download" @click="exportCurrent">导出</el-button>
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
import { ElMessage } from 'element-plus'
import { Search, Download } from '@element-plus/icons-vue'
import { getAnomalies, type Anomaly } from '@/api/anomaly'
import { exportToCsv } from '@/utils/export'

const searchQuery = ref('')
const dateRange = ref<[string, string] | null>(null)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

// 表格数据
const tableData = ref<Anomaly[]>([])

// 统计概览：由当前页数据汇总
const overviewStats = computed(() => {
  const items = tableData.value
  const costs = items.map((r) => r.total_cost || 0)
  const los = items.map((r) => r.los_days || 0).filter((v) => v > 0)
  return [
    { label: '本页病案数', value: items.length },
    { label: '总费用(元)', value: costs.reduce((a: number, b: number) => a + b, 0).toLocaleString() },
    { label: '平均住院日', value: los.length ? (los.reduce((a: number, b: number) => a + b, 0) / los.length).toFixed(1) + ' 天' : '-' },
    { label: '待处理异常', value: items.filter((r) => r.status === 0).length },
  ]
})

// 组装查询参数：搜索词/入院日期区间接入后端过滤（P2-4）
function buildParams(extra: Record<string, unknown> = {}) {
  const params: Record<string, unknown> = { ...extra }
  if (searchQuery.value.trim()) params.keyword = searchQuery.value.trim()
  if (dateRange.value?.[0]) params.start_date = dateRange.value[0]
  if (dateRange.value?.[1]) params.end_date = dateRange.value[1]
  return params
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
    const res = await getAnomalies(buildParams({ page: page.value, page_size: pageSize.value }))
    tableData.value = res?.items || []
    total.value = res?.total || 0
  } finally {
    loading.value = false
  }
}

// 导出当前筛选结果（后端 anomalies 分页上限 100，超出以 100 条为界）
async function exportCurrent() {
  try {
    const res = await getAnomalies(buildParams({ page: 1, page_size: 100 }))
    const rows = res?.items || []
    if (!rows.length) {
      ElMessage.info('当前筛选条件下无可导出数据')
      return
    }
    exportToCsv(
      `DRG明细_${new Date().toISOString().slice(0, 10)}`,
      [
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
      ],
      rows,
    )
  } catch {
    ElMessage.error('导出失败，请稍后重试')
  }
}

onMounted(() => {
  loadData()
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
.weight-high {
  color: #FF4D4F;
  font-weight: 600;
}
</style>
