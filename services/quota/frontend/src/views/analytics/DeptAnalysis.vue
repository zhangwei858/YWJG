<template>
  <div class="dept-analysis-page">
    <!-- 筛选区：月份 -->
    <el-card shadow="never" class="filter-card">
      <div class="filter-bar">
        <span class="filter-label">月份</span>
        <el-select v-model="monthKey" placeholder="全部月份" clearable style="width: 140px" @change="loadAll">
          <el-option v-for="m in months" :key="m" :label="m" :value="m" />
        </el-select>
        <el-button type="primary" :icon="Search" @click="loadAll">查询</el-button>
        <el-button :icon="Download" @click="exportCsv">导出</el-button>
        <span class="filter-tip">数据口径：按出院日期统计，手术/四级/微创占比 = 该类例数 ÷ 出院人次</span>
      </div>
    </el-card>

    <!-- 科室对比表格 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header"><span>科室对比</span></div>
      </template>
      <el-table v-loading="loading" :data="items" stripe border @row-click="openDetail" class="dept-table">
        <el-table-column type="index" label="序号" width="60" />
        <el-table-column prop="dept_name" label="科室" min-width="140" fixed="left" />
        <el-table-column prop="discharges" label="出院人次" width="100" sortable align="right" />
        <el-table-column prop="surgery_rate" label="手术占比" width="100" sortable align="right">
          <template #default="{ row }">
            <span :class="{ 'rate-high': row.surgery_rate >= 60 }">{{ fmt(row.surgery_rate) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="level4_rate" label="四级手术占比" width="110" sortable align="right">
          <template #default="{ row }">{{ fmt(row.level4_rate) }}%</template>
        </el-table-column>
        <el-table-column prop="minimal_rate" label="微创占比" width="100" sortable align="right">
          <template #default="{ row }">{{ fmt(row.minimal_rate) }}%</template>
        </el-table-column>
        <el-table-column prop="avg_los" label="平均住院日" width="110" sortable align="right">
          <template #default="{ row }">{{ fmt(row.avg_los) }}</template>
        </el-table-column>
        <el-table-column prop="avg_cost" label="例均费用(元)" width="120" sortable align="right">
          <template #default="{ row }">{{ fmt(row.avg_cost) }}</template>
        </el-table-column>
        <el-table-column prop="death_rate" label="死亡率" width="100" sortable align="right">
          <template #default="{ row }">
            <span :class="{ 'text-danger': row.death_rate > 0 }">{{ fmt(row.death_rate) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="noncompliant_rate" label="非医嘱离院率" width="120" sortable align="right">
          <template #default="{ row }">{{ fmt(row.noncompliant_rate) }}%</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 15, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @size-change="loadAll"
          @current-change="loadAll"
        />
      </div>
    </el-card>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>科室出院人次排行</span></div>
          </template>
          <div v-loading="loading" class="chart-box">
            <div ref="barRef" class="chart"></div>
            <el-empty v-if="!items.length" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>平均住院日 vs 例均费用</span></div>
          </template>
          <div v-loading="loading" class="chart-box">
            <div ref="scatterRef" class="chart"></div>
            <el-empty v-if="!items.length" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <div class="card-header"><span>手术占比 vs 四级手术占比</span></div>
          </template>
          <div v-loading="loading" class="chart-box">
            <div ref="compareRef" class="chart"></div>
            <el-empty v-if="!items.length" description="暂无数据" :image-size="60" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 科室详情抽屉 -->
    <el-drawer v-model="drawerVisible" :title="currentDept?.dept_name || ''" size="560px">
      <div v-if="currentDept" v-loading="detailLoading">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="出院人次">{{ currentDept.discharges }}</el-descriptions-item>
          <el-descriptions-item label="手术占比">{{ fmt(currentDept.surgery_rate) }}%</el-descriptions-item>
          <el-descriptions-item label="平均住院日">{{ fmt(currentDept.avg_los) }} 天</el-descriptions-item>
          <el-descriptions-item label="例均费用">{{ fmt(currentDept.avg_cost) }} 元</el-descriptions-item>
          <el-descriptions-item label="死亡率">
            <span :class="{ 'text-danger': currentDept.death_rate > 0 }">{{ fmt(currentDept.death_rate) }}%</span>
          </el-descriptions-item>
          <el-descriptions-item label="非医嘱离院率">{{ fmt(currentDept.noncompliant_rate) }}%</el-descriptions-item>
        </el-descriptions>
        <div class="mt-md">
          <div class="card-header">月度趋势（出院人次 / 例均费用）</div>
          <div ref="detailTrendRef" class="chart"></div>
        </div>
        <div class="mt-md">
          <div class="card-header">Top 病种（按病案数）</div>
          <el-table :data="topDiseases" stripe border size="small">
            <el-table-column prop="dx_name" label="诊断名称" min-width="180">
              <template #default="{ row }">
                <div class="dx-name">{{ row.dx_name }}</div>
                <div class="dx-code">{{ row.dx_code }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="case_count" label="病案数" width="80" align="right" />
            <el-table-column prop="avg_cost" label="例均费用" width="100" align="right">
              <template #default="{ row }">{{ fmt(row.avg_cost) }}</template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!topDiseases.length" description="该科室暂无病组数据" :image-size="60" />
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Download, Search } from '@element-plus/icons-vue'
import {
  getAnalyticsFilters,
  getAnalyticsOverview,
  getDeptStats,
  getDiseaseGroups,
  type DeptStatItem,
  type DiseaseGroupItem,
} from '@/api/medicalAnalytics'
import { exportToCsv } from '@/utils/export'

// ---------- 筛选 ----------
const months = ref<string[]>([])
const monthKey = ref('')
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)

// ---------- 数据 ----------
const loading = ref(false)
const items = ref<DeptStatItem[]>([])

function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

async function loadAll() {
  loading.value = true
  try {
    const data = await getDeptStats({ month_key: monthKey.value || undefined })
    items.value = data.items
    total.value = data.total
    renderCharts()
  } catch {
    /* 拦截器已提示 */
  } finally {
    loading.value = false
  }
}

function exportCsv() {
  exportToCsv(
    `科室分析_${monthKey.value || '全年'}_${new Date().toISOString().slice(0, 10)}`,
    [
      { key: 'dept_name', label: '科室' },
      { key: 'discharges', label: '出院人次' },
      { key: 'surgery_rate', label: '手术占比%' },
      { key: 'level4_rate', label: '四级手术占比%' },
      { key: 'minimal_rate', label: '微创占比%' },
      { key: 'avg_los', label: '平均住院日' },
      { key: 'avg_cost', label: '例均费用' },
      { key: 'death_rate', label: '死亡率%' },
      { key: 'noncompliant_rate', label: '非医嘱离院率%' },
    ],
    items.value as unknown as Array<Record<string, unknown>>,
  )
}

// ---------- 图表 ----------
const barRef = ref<HTMLElement>()
const scatterRef = ref<HTMLElement>()
const compareRef = ref<HTMLElement>()
const charts: echarts.ECharts[] = []

function initChart(el: HTMLElement, index: number): echarts.ECharts {
  const chart = echarts.init(el)
  charts[index] = chart
  return chart
}

function renderCharts() {
  const list = items.value
  // 1. 出院人次排行（横向条形，Top 15）
  const el1 = barRef.value
  if (el1) {
    const chart = charts[0] || initChart(el1, 0)
    const top = [...list].sort((a, b) => b.discharges - a.discharges).slice(0, 15)
    if (!top.length) {
      chart.clear()
    } else {
      chart.setOption({
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        grid: { left: 90, right: 30, top: 10, bottom: 20 },
        xAxis: { type: 'value', name: '人次' },
        yAxis: { type: 'category', data: top.map((d) => d.dept_name).reverse(), axisLabel: { fontSize: 11 } },
        series: [
          {
            type: 'bar',
            data: top.map((d) => d.discharges).reverse(),
            barMaxWidth: 14,
            itemStyle: { color: '#1A73E8', borderRadius: [0, 4, 4, 0] },
            label: { show: true, position: 'right' },
          },
        ],
      }, true)
    }
  }
  // 2. 平均住院日 vs 例均费用散点（气泡大小=出院人次）
  const el2 = scatterRef.value
  if (el2) {
    const chart = charts[1] || initChart(el2, 1)
    const data = list
      .filter((d) => d.avg_los !== null && d.avg_cost !== null)
      .map((d) => ({
        value: [d.avg_los, d.avg_cost, d.discharges, d.dept_name],
        name: d.dept_name,
      }))
    if (!data.length) {
      chart.clear()
    } else {
      chart.setOption({
        tooltip: {
          formatter: (p: unknown) => {
            const v = (p as { value: Array<number | string> }).value
            return `${v[3]}<br/>平均住院日：${v[0]} 天<br/>例均费用：${Number(v[1]).toLocaleString()} 元<br/>出院人次：${v[2]}`
          },
        },
        grid: { left: 70, right: 20, top: 30, bottom: 40 },
        xAxis: { type: 'value', name: '平均住院日(天)', scale: true },
        yAxis: { type: 'value', name: '例均费用(元)', scale: true, axisLabel: { formatter: (v: number) => (v >= 10000 ? `${(v / 10000).toFixed(1)}万` : `${v}`) } },
        series: [
          {
            type: 'scatter',
            data,
            symbolSize: (v: Array<number | string>) => Math.max(8, Math.min(50, Number(v[2]) / 15)),
            itemStyle: { color: 'rgba(26,115,232,0.6)' },
            label: {
              show: true,
              position: 'top',
              fontSize: 10,
              formatter: (p: unknown) => (p as { data: { name: string } }).data.name,
            },
            emphasis: { itemStyle: { color: '#E6423E' } },
          },
        ],
      }, true)
    }
  }
  // 3. 手术占比 vs 四级手术占比（对比柱图，Top 10）
  const el3 = compareRef.value
  if (el3) {
    const chart = charts[2] || initChart(el3, 2)
    const top = [...list].sort((a, b) => b.discharges - a.discharges).slice(0, 10)
    if (!top.length) {
      chart.clear()
    } else {
      chart.setOption({
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { data: ['手术占比', '四级手术占比'], bottom: 0 },
        grid: { left: 45, right: 20, top: 24, bottom: 45 },
        xAxis: { type: 'category', data: top.map((d) => d.dept_name), axisLabel: { rotate: 30, fontSize: 10 } },
        yAxis: { type: 'value', name: '%', max: 100 },
        series: [
          {
            name: '手术占比',
            type: 'bar',
            data: top.map((d) => d.surgery_rate),
            barMaxWidth: 18,
            itemStyle: { color: '#1A73E8', borderRadius: [4, 4, 0, 0] },
          },
          {
            name: '四级手术占比',
            type: 'bar',
            data: top.map((d) => d.level4_rate),
            barMaxWidth: 18,
            itemStyle: { color: '#F5A623', borderRadius: [4, 4, 0, 0] },
          },
        ],
      }, true)
    }
  }
}

// ---------- 科室详情抽屉 ----------
const drawerVisible = ref(false)
const detailLoading = ref(false)
const currentDept = ref<DeptStatItem | null>(null)
const topDiseases = ref<DiseaseGroupItem[]>([])
const detailTrendRef = ref<HTMLDivElement>()
let detailTrendChart: echarts.ECharts | null = null

async function openDetail(row: DeptStatItem) {
  currentDept.value = row
  drawerVisible.value = true
  detailLoading.value = true
  try {
    // 月度趋势：复用总览接口按科室过滤
    const ov = await getAnalyticsOverview({ dept_code: row.dept_code })
    // Top 病种：复用病组接口按科室过滤
    const dg = await getDiseaseGroups({ dept_code: row.dept_code, page_size: 10, sort: 'case_count', order: 'desc' })
    topDiseases.value = dg.items
    // 等待 v-if="currentDept" 的 DOM 挂载后再初始化图表，否则 ref 为空导致图表不渲染
    await nextTick()
    renderDetailChart(ov.monthly_trend)
  } catch {
    /* 拦截器已提示 */
  } finally {
    detailLoading.value = false
  }
}

function renderDetailChart(monthly: Array<{ month: string; discharges: number; avg_cost: number | null }>) {
  const el = detailTrendRef.value
  if (!el) return
  if (detailTrendChart) detailTrendChart.dispose()
  detailTrendChart = echarts.init(el)
  if (!monthly.length) {
    detailTrendChart.clear()
    return
  }
  detailTrendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['出院人次', '例均费用'], bottom: 0 },
    grid: { left: 48, right: 60, top: 30, bottom: 45 },
    xAxis: { type: 'category', data: monthly.map((m) => m.month), axisLabel: { rotate: 30 } },
    yAxis: [
      { type: 'value', name: '人次' },
      { type: 'value', name: '费用(元)', splitLine: { show: false }, axisLabel: { formatter: (v: number) => (v >= 10000 ? `${(v / 10000).toFixed(1)}万` : `${v}`) } },
    ],
    series: [
      { name: '出院人次', type: 'bar', data: monthly.map((m) => m.discharges), itemStyle: { color: '#1A73E8' }, barMaxWidth: 28 },
      { name: '例均费用', type: 'line', yAxisIndex: 1, data: monthly.map((m) => m.avg_cost), smooth: true, itemStyle: { color: '#F56C6C' } },
    ],
  }, true)
}

// ---------- 初始化 ----------
async function loadFilters() {
  const filters = await getAnalyticsFilters()
  months.value = filters.months
}

function onResize() {
  charts.forEach((c) => c?.resize())
  detailTrendChart?.resize()
}

onMounted(async () => {
  try {
    await loadFilters()
    await loadAll()
  } catch {
    /* 拦截器已提示 */
  }
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  charts.forEach((c) => c?.dispose())
  charts.length = 0
  detailTrendChart?.dispose()
})
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.filter-label {
  color: #606266;
  font-size: 13px;
}
.filter-tip {
  color: #909399;
  font-size: 12px;
}
.mt-md {
  margin-top: 14px;
}
.pager {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}
.card-header {
  font-weight: 600;
  font-size: 14px;
}
.chart-box {
  position: relative;
  min-height: 300px;
}
.chart {
  width: 100%;
  height: 300px;
}
.chart-box:has(.el-empty) .chart {
  display: none;
}
.text-danger {
  color: #f56c6c;
  font-weight: 600;
}
.rate-high {
  color: #67c23a;
  font-weight: 600;
}
.dx-name {
  font-size: 13px;
  color: #303133;
}
.dx-code {
  font-size: 12px;
  color: #909399;
}
.dept-table {
  cursor: pointer;
}
</style>
