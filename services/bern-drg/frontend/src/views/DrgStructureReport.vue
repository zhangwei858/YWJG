<template>
  <div class="report-page">
    <!-- 筛选栏 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">出院日期</span>
        <el-date-picker
          v-model="monthKey"
          type="month"
          placeholder="选择月份"
          value-format="YYYY-MM"
          clearable
          style="width: 150px"
        />
        <el-button type="primary" :icon="Search" @click="page=1; loadReport()">查询</el-button>
        <el-button :icon="Download" @click="handleExport">导出数据</el-button>
      </div>
    </el-card>

    <!-- Tab切换：已开展/未开展 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header" style="display:flex;align-items:center;gap:16px">
          <span>疾病结构DRG（{{ statusLabel }}）</span>
          <el-tag :type="status === 'active' ? 'success' : 'info'" size="small">共 {{ total }} 条</el-tag>
        </div>
      </template>
      <div class="tab-bar">
        <el-button
          v-for="s in statusOptions"
          :key="s.value"
          :type="status === s.value ? 'primary' : ''"
          @click="status = s.value as 'active' | 'inactive'; page = 1; loadReport()"
        >{{ s.label }}</el-button>
      </div>

      <el-table :data="items" stripe border size="small" v-loading="loading" style="margin-top:12px">
        <el-table-column prop="drg_code" label="DRG" width="80" sortable />
        <el-table-column prop="drg_name" label="DRG名称" min-width="220" show-overflow-tooltip />
        <el-table-column prop="weight" label="权重" width="80" align="right" sortable>
          <template #default="{ row }">{{ row.weight != null ? row.weight.toFixed(4) : '-' }}</template>
        </el-table-column>
        <el-table-column label="病例数" width="90" align="right" sortable>
          <template #default="{ row }">{{ row.case_count }}</template>
        </el-table-column>
        <el-table-column label="例均住院日" width="110" align="right" sortable>
          <template #default="{ row }">{{ row.avg_los != null ? row.avg_los.toFixed(2) : '-' }}</template>
        </el-table-column>
        <el-table-column label="例均费用" width="120" align="right" sortable>
          <template #default="{ row }">{{ row.avg_cost != null ? row.avg_cost.toLocaleString() : '-' }}</template>
        </el-table-column>
        <el-table-column prop="risk_level" label="风险等级" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="riskTagType(row.risk_level)" size="small">{{ row.risk_level }}</el-tag>
          </template>
        </el-table-column>
      </el-table>

      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          :total="total"
          :page-size="pageSize"
          :page-sizes="[15, 30, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @size-change="loadReport"
          @current-change="loadReport"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import { getDrgStructureReport, exportIndicatorReport, type DrgStructureItem } from '@/api/indicatorReports'
import { exportToCsv } from '@/utils/export'

const loading = ref(false)
const monthKey = ref('')
const status = ref<'active' | 'inactive'>('active')
const page = ref(1)
const pageSize = ref(15)
const total = ref(0)
const items = ref<DrgStructureItem[]>([])

const statusOptions = [
  { label: '已开展', value: 'active' },
  { label: '未开展', value: 'inactive' },
]
const statusLabel = computed(() => statusOptions.find(s => s.value === status.value)?.label || '')

function riskTagType(level: string): string {
  if (level === '低风险') return 'success'
  if (level === '中风险') return 'warning'
  return 'danger'
}

async function loadReport() {
  loading.value = true
  try {
    const res = await getDrgStructureReport({
      month_key: monthKey.value || undefined,
      status: status.value,
      page: page.value,
      page_size: pageSize.value,
    })
    items.value = res.items
    total.value = res.total
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function handleExport() {
  const type = status.value === 'active' ? 'drg_active' : 'drg_inactive'
  try {
    const res = await exportIndicatorReport({ report_type: type, month_key: monthKey.value || undefined })
    // BERNDRG-018：改前把 items 直接 JSON.stringify 成 .json 文件下载。
    // 后端导出项已是中文表头的扁平行，列序取首行键序，统一走 CSV（含公式注入防护）。
    const rows = res.items ?? []
    if (rows.length === 0) return
    const columns = Object.keys(rows[0]).map((key) => ({ key, label: key }))
    exportToCsv(`DRG疾病结构_${statusLabel.value}_${monthKey.value || '全部期间'}`, columns, rows)
  } catch { /* 拦截器已提示 */ }
}

onMounted(() => { loadReport() })
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-card .filter-bar { display: flex; align-items: center; gap: 12px; }
.filter-label { font-size: 13px; color: #64748b; white-space: nowrap; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.tab-bar { display: flex; gap: 8px; margin-bottom: 8px; }
.pager { margin-top: 14px; display: flex; justify-content: flex-end; }
</style>
