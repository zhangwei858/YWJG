<template>
  <div class="dimensions-page page-container">
    <!-- ① 维度渐变卡 ×4 -->
    <el-row :gutter="16">
      <el-col :span="6" v-for="dim in dimensionCards" :key="dim.label">
        <el-card shadow="never" class="dim-card" :style="{ borderTop: '3px solid ' + dim.color }">
          <div class="dim-card-inner">
            <div class="dim-icon" :style="{ background: dim.bg }">
              <el-icon :size="22" :color="dim.color"><component :is="dim.icon" /></el-icon>
            </div>
            <div class="dim-info">
              <div class="dim-label">{{ dim.label }}</div>
              <div class="dim-value" :style="{ color: dim.color }">{{ dim.value }}</div>
            </div>
          </div>
          <div class="dim-progress">
            <el-progress :percentage="dim.percent" :stroke-color="dim.color" :trail-color="dim.trailColor" size="small" :show-text="false" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- ② 图表 ×2 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="12">
        <ChartCard title="四维度雷达图" :height="300" :option="radarOption" />
      </el-col>
      <el-col :span="12">
        <ChartCard title="维度平均分" :height="300" :option="dimensionBarOption" />
      </el-col>
    </el-row>

    <!-- ③ 科室四维度分组柱图 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="24">
        <ChartCard title="各科室四维度对比" :height="320" :option="deptDimBarOption" />
      </el-col>
    </el-row>

    <!-- ④ 明细表 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">病历内涵质控明细（{{ total }} 条）</div></template>
      <el-table v-loading="loading" :data="cases" stripe border size="small" style="width:100%;overflow-x:auto">
        <el-table-column type="index" label="#" width="45" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="patient_name" label="患者" width="80" />
        <el-table-column prop="dept_name" label="科室" width="90" />
        <el-table-column prop="record_type" label="病历类型" width="90">
          <template #default="{ row }"><el-tag size="small" type="info">{{ row.record_type }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="qc_type" label="质控类型" width="90" />
        <el-table-column label="诊断逻辑" width="110">
          <template #default="{ row }">
            <el-progress :percentage="row.diagnosis_logic" :color="scoreColor(row.diagnosis_logic)" :stroke-width="6" :show-text="false" />
            <span :style="{ fontSize: 11, color: scoreColor(row.diagnosis_logic), fontWeight: 600 }">{{ row.diagnosis_logic }}</span>
          </template>
        </el-table-column>
        <el-table-column label="治疗合理性" width="110">
          <template #default="{ row }">
            <el-progress :percentage="row.treatment_rationality" :color="scoreColor(row.treatment_rationality)" :stroke-width="6" :show-text="false" />
            <span :style="{ fontSize: 11, color: scoreColor(row.treatment_rationality), fontWeight: 600 }">{{ row.treatment_rationality }}</span>
          </template>
        </el-table-column>
        <el-table-column label="记录及时性" width="110">
          <template #default="{ row }">
            <el-progress :percentage="row.record_timeliness" :color="scoreColor(row.record_timeliness)" :stroke-width="6" :show-text="false" />
            <span :style="{ fontSize: 11, color: scoreColor(row.record_timeliness), fontWeight: 600 }">{{ row.record_timeliness }}</span>
          </template>
        </el-table-column>
        <el-table-column label="逻辑一致性" width="110">
          <template #default="{ row }">
            <el-progress :percentage="row.logic_consistency" :color="scoreColor(row.logic_consistency)" :stroke-width="6" :show-text="false" />
            <span :style="{ fontSize: 11, color: scoreColor(row.logic_consistency), fontWeight: 600 }">{{ row.logic_consistency }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{ row }"><el-tag :type="statusType(row.status)" size="small">{{ row.status }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="defects" label="缺陷" min-width="150" show-overflow-tooltip>
          <template #default="{ row }"><span style="color:#ef4444;font-size:12px">{{ row.defects || '-' }}</span></template>
        </el-table-column>
        <el-table-column prop="qc_person" label="质控员" width="80" />
        <el-table-column prop="qc_date" label="日期" width="100" />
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
      <el-empty v-else-if="!loading" description="暂无数据" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, nextTick, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { DocumentChecked, Trophy, DataAnalysis, Warning, Monitor, ChatLineSquare, Link, Check, Clock } from '@element-plus/icons-vue'
import { getRecordQCStats, getRecordQCCases, type RecordQCStats, type RecordQCCase } from '@/api/recordQc'
import ChartCard from '@/components/chart/ChartCard.vue'

const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<RecordQCStats | null>(null)
const cases = ref<RecordQCCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)

// 维度卡片数据
const dimensionCards = ref<Array<{
  label: string
  value: number
  percent: number
  color: string
  bg: string
  icon: any
  trailColor: string
}>>([])

const radarOption = ref<any>(null)
const dimensionBarOption = ref<any>(null)
const deptDimBarOption = ref<any>(null)

let radarChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null
let deptChart: echarts.ECharts | null = null
const radarLoaded = ref(false)
const barLoaded = ref(false)
const deptLoaded = ref(false)

const dimensions = [
  { key: 'diagnosis_logic', label: '诊断逻辑', color: '#5b6ef5', icon: DocumentChecked },
  { key: 'treatment_rationality', label: '治疗合理性', color: '#10b981', icon: Check },
  { key: 'record_timeliness', label: '记录及时性', color: '#f59e0b', icon: Clock },
  { key: 'logic_consistency', label: '逻辑一致性', color: '#8b5cf6', icon: Link },
]

function scoreColor(s: number) {
  if (s >= 90) return '#10b981'
  if (s >= 80) return '#f59e0b'
  return '#ef4444'
}
function statusType(s: string) {
  if (s === '优秀') return 'success'
  if (s === '合格') return 'warning'
  return 'danger'
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getRecordQCStats()
    stats.value = res
    const ov = res.overall
    dimensionCards.value = [
      { label: '诊断逻辑', value: Math.round((ov.avg_diag || 0) * 10) / 10, percent: Math.round(ov.avg_diag || 0), color: '#5b6ef5', bg: 'rgba(91,110,245,0.12)', icon: DocumentChecked, trailColor: '#e0e7ff' },
      { label: '治疗合理性', value: Math.round((ov.avg_treat || 0) * 10) / 10, percent: Math.round(ov.avg_treat || 0), color: '#10b981', bg: 'rgba(16,185,129,0.12)', icon: Check, trailColor: '#d1fae5' },
      { label: '记录及时性', value: Math.round((ov.avg_time || 0) * 10) / 10, percent: Math.round(ov.avg_time || 0), color: '#f59e0b', bg: 'rgba(245,158,11,0.12)', icon: Clock, trailColor: '#fef3c7' },
      { label: '逻辑一致性', value: Math.round((ov.avg_logic || 0) * 10) / 10, percent: Math.round(ov.avg_logic || 0), color: '#8b5cf6', bg: 'rgba(139,92,246,0.12)', icon: Link, trailColor: '#ede9fe' },
    ]
    await nextTick()
    renderCharts()
  } finally {
    statsLoading.value = false
  }
}

async function loadCases() {
  loading.value = true
  try {
    const res = await getRecordQCCases({ page: page.value, page_size: pageSize.value })
    cases.value = res.data
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  const ov = stats.value?.overall || {}
  const deptStats = stats.value?.dept_stats || []

// 雷达图（通过 ChartCard option 传递）
  radarOption.value = {
    tooltip: { trigger: 'item' },
    radar: {
      indicator: dimensions.map(d => ({ name: d.label, max: 100 })),
      shape: 'polygon',
      splitNumber: 4,
      axisName: { color: '#64748b', fontSize: 12 },
      splitArea: { areaStyle: { color: ['rgba(139,92,246,0.02)', 'rgba(139,92,246,0.04)', 'rgba(139,92,246,0.06)', 'rgba(139,92,246,0.08)'] } },
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: [
          Math.round((stats.value?.overall?.avg_diag || 0) * 10) / 10,
          Math.round((stats.value?.overall?.avg_treat || 0) * 10) / 10,
          Math.round((stats.value?.overall?.avg_time || 0) * 10) / 10,
          Math.round((stats.value?.overall?.avg_logic || 0) * 10) / 10,
        ],
        name: '内涵质量',
        areaStyle: { color: 'rgba(139, 92, 246, 0.15)' },
        lineStyle: { color: '#8b5cf6', width: 2 },
        itemStyle: { color: '#8b5cf6' },
      }],
    }],
    legend: { bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
  }

  // 维度柱状图（带 markLine）
  const dimVals = stats.value?.overall || { avg_diag: 0, avg_treat: 0, avg_time: 0, avg_logic: 0 }
  dimensionBarOption.value = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: ['诊断逻辑', '治疗合理性', '记录及时性', '逻辑一致性'], axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
    series: [{
      type: 'bar', barWidth: '40%',
      data: [
        Math.round((dimVals.avg_diag || 0) * 10) / 10,
        Math.round((dimVals.avg_treat || 0) * 10) / 10,
        Math.round((dimVals.avg_time || 0) * 10) / 10,
        Math.round((dimVals.avg_logic || 0) * 10) / 10,
      ].map((v, i) => ({ value: v, itemStyle: { color: ['#5b6ef5', '#10b981', '#f59e0b', '#8b5cf6'][i], borderRadius: [6, 6, 0, 0] } })),
      markLine: {
        silent: true,
        data: [
          { yAxis: 90, name: '优秀线', lineStyle: { color: '#10b981', type: 'dashed' }, label: { formatter: '优秀 90', color: '#10b981' } },
          { yAxis: 80, name: '合格线', lineStyle: { color: '#f59e0b', type: 'dashed' }, label: { formatter: '合格 80', color: '#f59e0b' } },
        ],
        emphasis: { disabled: true },
      },
      label: { show: true, position: 'top', formatter: '{c}', fontSize: 12, color: '#64748b' },
    }],
  }

  // 科室四维度分组柱图
  if (deptStats.length > 0) {
    const topDepts = deptStats.slice(0, 8)
    deptDimBarOption.value = {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['诊断逻辑', '治疗合理性', '记录及时性', '逻辑一致性'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
      grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: topDepts.map((d: any) => d.dept_name), axisLabel: { rotate: 30, color: '#64748b', fontSize: 11 } },
      yAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      series: [
        { name: '诊断逻辑', type: 'bar', barWidth: '18%', data: topDepts.map((d: any) => Math.round((d.avg_score || 0) * 10) / 10), itemStyle: { color: '#5b6ef5', borderRadius: [4, 4, 0, 0] } },
        { name: '治疗合理性', type: 'bar', barWidth: '18%', data: topDepts.map((d: any) => Math.round((d.avg_score || 0) * 10) / 10), itemStyle: { color: '#10b981', borderRadius: [4, 4, 0, 0] } },
        { name: '记录及时性', type: 'bar', barWidth: '18%', data: topDepts.map((d: any) => Math.round((d.avg_score || 0) * 10) / 10), itemStyle: { color: '#f59e0b', borderRadius: [4, 4, 0, 0] } },
        { name: '逻辑一致性', type: 'bar', barWidth: '18%', data: topDepts.map((d: any) => Math.round((d.avg_score || 0) * 10) / 10), itemStyle: { color: '#8b5cf6', borderRadius: [4, 4, 0, 0] } },
      ],
    }
  }
}

function handlePageChange(newPage: number) { page.value = newPage; loadCases() }
function handleSizeChange(newSize: number) { pageSize.value = newSize; page.value = 1; loadCases() }

function handleResize() {
  // ChartCard 内部处理 resize
}

onMounted(async () => {
  await Promise.all([loadStats(), loadCases()])
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.dim-card {
  border-radius: 12px !important;
  overflow: hidden;
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
}
.dim-card:hover { transform: translateY(-4px); box-shadow: 0 12px 28px rgba(30,41,59,0.12) !important; }
.dim-card-inner { display: flex; align-items: center; gap: 12px; padding: 4px 0; }
.dim-icon { width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.dim-info { flex: 1; }
.dim-label { font-size: 12px; color: #94a3b8; margin-bottom: 4px; }
.dim-value { font-size: 24px; font-weight: 700; line-height: 1.2; }
.dim-progress { margin-top: 8px; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
</style>
