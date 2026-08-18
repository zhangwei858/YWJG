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

    <!-- 全院 DRG 汇总 -->
    <div class="stat-row mt-md">
      <el-card shadow="never" class="stat-card">
        <div class="stat-label">全院 CMI</div>
        <div class="stat-value">{{ report?.hospital?.cmi ?? '-' }}</div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-label">入组病例</div>
        <div class="stat-value">{{ report?.hospital?.grouped_cases ?? 0 }}</div>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <div class="stat-label">未入组病例</div>
        <div class="stat-value">{{ report?.hospital?.ungrouped_cases ?? 0 }}</div>
      </el-card>
    </div>
    <div class="note text-muted" v-if="report?.hospital?.note">{{ report.hospital.note }}</div>

    <!-- 科室明细 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">手术分析（按科室）</div></template>
      <el-table :data="report?.items ?? []" stripe border size="small" v-loading="loading">
        <el-table-column type="index" label="序号" width="55" fixed />
        <el-table-column prop="dept" label="科室" min-width="140" fixed />
        <el-table-column prop="total" label="病例数" width="85" align="right" sortable />
        <el-table-column prop="surgeries" label="手术例数" width="95" align="right" sortable />
        <el-table-column label="手术占比(%)" width="100" align="right">
          <template #default="{ row }">{{ fmt(row.surgery_ratio) }}</template>
        </el-table-column>
        <el-table-column prop="level3" label="三级手术" width="90" align="right" />
        <el-table-column prop="level4" label="四级手术" width="90" align="right" />
        <el-table-column prop="level34" label="三四级手术合计" width="115" align="right" sortable />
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
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getSurgeryAnalysis, exportExcelReport } from '@/api/excelReports'

const loading = ref(false)
const monthKey = ref('')
const report = ref<Awaited<ReturnType<typeof getSurgeryAnalysis>> | null>(null)

function fmt(v: number | null | undefined, digits = 2): string {
  if (v == null) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

async function loadReport() {
  loading.value = true
  try {
    report.value = await getSurgeryAnalysis({ month_key: monthKey.value || undefined })
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  try {
    const res = await exportExcelReport({ report_type: 'surgery_analysis', month_key: monthKey.value || undefined })
    const blob = new Blob([JSON.stringify(res.items, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `手术分析_${monthKey.value || '全部'}.json`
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
.stat-row { display: flex; gap: 16px; }
.stat-card { flex: 1; }
.stat-label { font-size: 13px; color: #64748b; }
.stat-value { font-size: 24px; font-weight: 700; color: #1e293b; margin-top: 6px; }
.note { margin-top: 8px; font-size: 12px; }
.text-muted { color: #909399; }
</style>
