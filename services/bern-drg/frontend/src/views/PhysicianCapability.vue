<template>
  <div class="report-page">
    <!-- 筛选栏 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">出院月份</span>
        <el-date-picker
          v-model="monthKey"
          type="month"
          placeholder="全部期间"
          value-format="YYYY-MM"
          clearable
          style="width: 150px"
        />
        <el-button type="primary" :icon="Search" @click="loadReport">查询</el-button>
        <el-button :icon="Download" @click="handleExport">导出数据</el-button>
      </div>
    </el-card>

    <!-- 汇总 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          医师医疗服务能力分析（{{ report?.total_cases ?? 0 }} 例 / 手术 {{ report?.total_surgeries ?? 0 }} 例）
        </div>
      </template>
      <el-table :data="report?.items ?? []" stripe border size="small" v-loading="loading">
        <el-table-column type="index" label="序号" width="55" fixed />
        <el-table-column prop="dept" label="科室" min-width="140" fixed />
        <el-table-column prop="total" label="病例数" width="80" align="right" sortable />
        <el-table-column label="手术占比(%)" width="100" align="right">
          <template #default="{ row }">{{ fmt(row.surgery_ratio) }}</template>
        </el-table-column>
        <el-table-column label="平均住院日" width="95" align="right">
          <template #default="{ row }">{{ fmt(row.avg_los) }}</template>
        </el-table-column>
        <el-table-column label="次均费用(元)" width="110" align="right">
          <template #default="{ row }">{{ fmt(row.avg_cost, 0) }}</template>
        </el-table-column>
        <el-table-column label="次均药费(元)" width="110" align="right">
          <template #default="{ row }">{{ fmt(row.avg_drug, 0) }}</template>
        </el-table-column>
        <el-table-column label="次均耗材费(元)" width="115" align="right">
          <template #default="{ row }">{{ fmt(row.avg_material, 0) }}</template>
        </el-table-column>
        <el-table-column label="药占比(%)" width="95" align="right">
          <template #default="{ row }">{{ fmt(row.drug_ratio) }}</template>
        </el-table-column>
        <el-table-column label="耗材占比(%)" width="105" align="right">
          <template #default="{ row }">{{ fmt(row.material_ratio) }}</template>
        </el-table-column>
        <el-table-column prop="surgeries" label="手术介入例数" width="105" align="right" sortable />
        <el-table-column label="次均手术治疗费(元)" width="130" align="right">
          <template #default="{ row }">{{ fmt(row.avg_surgery_fee, 0) }}</template>
        </el-table-column>
        <el-table-column label="次均手术材料费(元)" width="135" align="right">
          <template #default="{ row }">{{ fmt(row.avg_surgery_material, 0) }}</template>
        </el-table-column>
        <el-table-column prop="drg_groups" label="DRGs组数" width="95" align="right" sortable />
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getPhysicianCapability, exportExcelReport } from '@/api/excelReports'

const loading = ref(false)
const monthKey = ref('')
const report = ref<Awaited<ReturnType<typeof getPhysicianCapability>> | null>(null)

function fmt(v: number | null | undefined, digits = 2): string {
  if (v == null) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

async function loadReport() {
  loading.value = true
  try {
    report.value = await getPhysicianCapability({ month_key: monthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  try {
    const res = await exportExcelReport({ report_type: 'physician_capability', month_key: monthKey.value || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `医师医疗服务能力分析_${monthKey.value || '全部'}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch { /* 拦截器已提示 */ }
}

onMounted(() => { loadReport() })
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-card .filter-bar { display: flex; align-items: center; gap: 12px; }
.filter-label { font-size: 13px; color: #64748b; white-space: nowrap; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
</style>
