<template>
  <div class="drug-usage-page">
    <!-- 统计卡片区 -->
    <el-row :gutter="16" v-loading="statsLoading">
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-blue">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(59,130,246,0.12)">
              <el-icon :size="28" color="#3b82f6"><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#3b82f6">{{ totalAudit }}</div>
              <div class="stat-label">审核总例数</div>
            </div>
          </div>
          <div class="stat-sub">涵盖全部药物类别</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-red">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="28" color="#ef4444"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#ef4444">{{ totalUnreasonable }}</div>
              <div class="stat-label">不合理用药</div>
            </div>
          </div>
          <div class="stat-sub">例数（需关注）</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-orange">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(245,158,11,0.12)">
              <el-icon :size="28" color="#f59e0b"><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#f59e0b">{{ overallRate }}%</div>
              <div class="stat-label">不合理率</div>
            </div>
          </div>
          <div class="stat-sub">不合理/审核总数</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-green">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="28" color="#10b981"><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ qualifiedDepts }}/{{ stats.length }}</div>
              <div class="stat-label">达标科室</div>
            </div>
          </div>
          <div class="stat-sub">不合理率≤10%</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :xs="24" :md="12">
        <el-card shadow="never">
          <template #header><span class="card-title">各类药物使用率与DDDs对比</span></template>
          <div ref="usageChartRef" class="chart-box"></div>
          <el-empty v-if="!usageChartLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :xs="24" :md="12">
        <el-card shadow="never">
          <template #header><span class="card-title">各类药物不合理用药率</span></template>
          <div ref="unreasonChartRef" class="chart-box"></div>
          <el-empty v-if="!unreasonChartLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据表格 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>合理用药审核明细（{{ total }} 条）</span>
        </div>
      </template>
      <el-table v-loading="loading" :data="cases" stripe border size="small">
        <el-table-column type="index" label="序号" width="50" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="record_month" label="统计月份" width="100" sortable="custom" />
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="drug_category" label="药物类别" width="130">
          <template #default="{ row }">
            <el-tag size="small" type="info">{{ row.drug_category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="usage_rate" label="使用率" width="130">
          <template #default="{ row }">
            <el-progress :percentage="row.usage_rate" :color="row.usage_rate > 25 ? '#ef4444' : row.usage_rate > 15 ? '#f59e0b' : '#10b981'" :stroke-width="8" />
          </template>
        </el-table-column>
        <el-table-column prop="ddd_value" label="DDDs" width="80" sortable="custom" align="center">
          <template #default="{ row }"><span :style="{ fontWeight:600 }">{{ row.ddd_value }}</span></template>
        </el-table-column>
        <el-table-column prop="audit_count" label="审核数" width="80" align="center" sortable="custom" />
        <el-table-column prop="unreasonable_count" label="不合理数" width="90" align="center">
          <template #default="{ row }">
            <span :style="{ color: row.unreasonable_count > 0 ? '#ef4444' : '#94a3b8', fontWeight: row.unreasonable_count > 0 ? 600 : 400 }">{{ row.unreasonable_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="不合理率" width="100" align="center">
          <template #default="{ row }">
            <span :style="{ color: rateColor(row), fontWeight:600 }">{{ unreasonableRate(row) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === '预警' ? 'danger' : 'success'" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="total > 0"
        style="margin-top:12px;justify-content:flex-end"
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[10, 15, 20]"
        @current-change="handlePageChange"
        @size-change="handleSizeChange"
      />
      <el-empty v-else-if="!loading" description="暂无用药数据" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Document, Warning, TrendCharts, CircleCheck } from '@element-plus/icons-vue'
import { getDrugUsageStats, getDrugUsageCases, type DrugUsageStats, type DrugUsageCase } from '@/api/drugUsage'

const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<DrugUsageStats[]>([])
const cases = ref<DrugUsageCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)
const sortField = ref('record_month')
const sortOrder = ref('DESC')

const usageChartRef = ref<HTMLElement>()
const unreasonChartRef = ref<HTMLElement>()
const usageChart = ref<echarts.ECharts | null>(null)
const unreasonChart = ref<echarts.ECharts | null>(null)
const usageChartLoaded = ref(false)
const unreasonChartLoaded = ref(false)

const totalAudit = computed(() => stats.value.reduce((s, r) => s + (r.total_audit || 0), 0))
const totalUnreasonable = computed(() => stats.value.reduce((s, r) => s + (r.total_unreasonable || 0), 0))
const overallRate = computed(() => totalAudit.value > 0 ? Math.round((totalUnreasonable.value / totalAudit.value) * 1000) / 10 : 0)
const qualifiedDepts = computed(() => stats.value.filter(s => (s.unreasonable_rate || 0) <= 10).length)

function rateColor(row: DrugUsageCase): string {
  const rate = row.audit_count > 0 ? (row.unreasonable_count / row.audit_count) * 100 : 0
  if (rate > 10) return '#ef4444'
  if (rate > 5) return '#f59e0b'
  return '#10b981'
}
function unreasonableRate(row: DrugUsageCase): string {
  if (row.audit_count === 0) return '0.0'
  return (Math.round((row.unreasonable_count / row.audit_count) * 1000) / 10).toString()
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getDrugUsageStats()
    stats.value = res || []
    await nextTick()
    renderCharts()
  } finally {
    statsLoading.value = false
  }
}

async function loadCases() {
  loading.value = true
  try {
    const res = await getDrugUsageCases({
      page: page.value,
      page_size: pageSize.value,
      sort_field: sortField.value,
      sort_order: sortOrder.value,
    })
    cases.value = res.data
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  // 使用率与DDDs对比图
  if (usageChartRef.value) {
    if (!usageChart.value) usageChart.value = echarts.init(usageChartRef.value)
    usageChart.value.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['平均使用率(%)', '平均DDDs'], bottom: 0 },
      grid: { left: '3%', right: '6%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: stats.value.map(s => s.drug_category), axisLabel: { rotate: 20, fontSize: 11 } },
      yAxis: [
        { type: 'value', name: '使用率(%)' },
        { type: 'value', name: 'DDDs' },
      ],
      series: [
        {
          name: '平均使用率(%)', type: 'bar', barWidth: '35%',
          data: stats.value.map(s => Math.round((s.avg_usage || 0) * 10) / 10),
          itemStyle: { color: '#3b82f6', borderRadius: [6, 6, 0, 0] },
        },
        {
          name: '平均DDDs', type: 'line', yAxisIndex: 1, smooth: true,
          data: stats.value.map(s => Math.round((s.avg_ddd || 0) * 10) / 10),
          itemStyle: { color: '#f59e0b' }, lineStyle: { width: 2 }, symbolSize: 7,
        },
      ],
    })
    usageChartLoaded.value = true
  }

  // 不合理用药率横向柱图
  if (unreasonChartRef.value) {
    if (!unreasonChart.value) unreasonChart.value = echarts.init(unreasonChartRef.value)
    unreasonChart.value.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '8%', bottom: '3%', top: '8%', containLabel: true },
      xAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
      yAxis: { type: 'category', data: [...stats.value].reverse().map(s => s.drug_category), axisLabel: { fontSize: 11 } },
      series: [{
        name: '不合理率',
        type: 'bar',
        barWidth: '55%',
        data: [...stats.value].reverse().map(s => ({
          value: s.unreasonable_rate || 0,
          itemStyle: {
            color: (s.unreasonable_rate || 0) > 10 ? '#ef4444' : (s.unreasonable_rate || 0) > 5 ? '#f59e0b' : '#10b981',
            borderRadius: [0, 4, 4, 0],
          },
        })),
        label: { show: true, position: 'right', formatter: '{c}%' },
      }],
    })
    unreasonChartLoaded.value = true
  }
}

function handlePageChange(newPage: number) { page.value = newPage; loadCases() }
function handleSizeChange(newSize: number) { pageSize.value = newSize; page.value = 1; loadCases() }
function handleSortChange({ prop, order }: { prop: string; order: string }) {
  sortField.value = prop || 'record_month'
  sortOrder.value = order === 'ascending' ? 'ASC' : 'DESC'
  loadCases()
}

onMounted(() => { Promise.all([loadStats(), loadCases()]) })
watch(() => stats.value.length, () => { nextTick(() => renderCharts()) })
const handleResize = () => { usageChart.value?.resize(); unreasonChart.value?.resize() }
window.addEventListener('resize', handleResize)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  usageChart.value?.dispose(); usageChart.value = null
  unreasonChart.value?.dispose(); unreasonChart.value = null
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.chart-box { width: 100%; height: 280px; }
.card-title { font-size: 14px; font-weight: 600; color: #1e293b; }
.card-header { display: flex; align-items: center; justify-content: space-between; }
.stat-card { border-radius: 10px; overflow: hidden; transition: transform 0.2s; }
.stat-card:hover { transform: translateY(-2px); }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; min-width: 0; }
.stat-value { font-size: 26px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.stat-sub { font-size: 11px; color: #cbd5e1; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f1f5f9; }
</style>
