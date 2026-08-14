<template>
  <div class="defects-page page-container">
    <!-- ① 统计卡 ×4 -->
    <el-row :gutter="16">
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="24" color="#ef4444"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#ef4444">{{ stats?.overall?.total_defects ?? 0 }}</div>
              <div class="stat-label">总缺陷数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(245,158,11,0.12)">
              <el-icon :size="24" color="#f59e0b"><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#f59e0b">{{ stats?.overall?.grade_b ?? 0 }}</div>
              <div class="stat-label">乙级病历</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="24" color="#dc2626"><CircleClose /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#dc2626">{{ stats?.overall?.grade_c ?? 0 }}</div>
              <div class="stat-label">丙级病历</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="24" color="#10b981"><Check /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ noDefectRate }}%</div>
              <div class="stat-label">无缺陷率</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- ② 图表 ×3 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <ChartCard title="缺陷类型分布" :height="280" :option="pieOption" />
      </el-col>
      <el-col :span="8">
        <ChartCard title="科室缺陷排名" :height="280" :option="barOption" />
      </el-col>
      <el-col :span="8">
        <ChartCard title="质控类型分析" :height="280" :option="typeOption" />
      </el-col>
    </el-row>

    <!-- ③ 缺陷排名列表 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-title">缺陷排名 Top10</div></template>
      <div v-loading="statsLoading">
        <div v-for="(item, idx) in defectRanking" :key="item.type" class="rank-item">
          <el-tag :type="idx < 3 ? ['danger','warning','info'][idx] : 'info'" size="small" round style="width:24px;text-align:center">{{ idx + 1 }}</el-tag>
          <span class="rank-desc">{{ item.type }}</span>
          <div style="flex:1;margin:0 12px">
            <el-progress :percentage="Math.round(item.count / (defectRanking[0]?.count || 1) * 100)" :stroke-color="idx < 3 ? '#ef4444' : idx < 6 ? '#f59e0b' : '#94a3b8'" :show-text="false" />
          </div>
          <span class="rank-count">{{ item.count }} 次</span>
        </div>
        <el-empty v-if="defectRanking.length === 0" description="暂无缺陷数据" :image-size="50" />
      </div>
    </el-card>

    <!-- ④ 明细表 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">缺陷明细（{{ total }} 条）</div></template>
      <el-table v-loading="loading" :data="cases" stripe border size="small" style="width:100%">
        <el-table-column type="index" label="序号" width="50" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <el-table-column prop="record_id" label="病案号" width="110">
          <template #default="{ row }"><el-tag size="small" type="info" effect="plain">{{ row.record_id }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="patient_name" label="患者" width="80" />
        <el-table-column prop="dept_name" label="科室" width="100" />
        <el-table-column prop="qc_type" label="质控类型" width="90">
          <template #default="{ row }"><el-tag size="small">{{ row.qc_type }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="score" label="评分" width="90">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.score), fontWeight:600 }">{{ row.score }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="等级" width="75">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="defect_count" label="缺陷数" width="75" align="center">
          <template #default="{ row }">
            <el-tag :type="row.defect_count > 0 ? 'danger' : 'success'" size="small">{{ row.defect_count }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="defects" label="缺陷描述" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.defects" style="color:#ef4444;font-size:12px">{{ row.defects }}</span>
            <span v-else style="color:#94a3b8;font-size:12px">无</span>
          </template>
        </el-table-column>
        <el-table-column prop="checker" label="质控员" width="80" />
        <el-table-column prop="check_date" label="检查日期" width="100" />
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
      <el-empty v-else-if="!loading" description="暂无缺陷数据" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Warning, Document, CircleClose, Check } from '@element-plus/icons-vue'
import { getHomepageQCStats, getHomepageQCCases, type HomepageQCStats, type HomepageQCCase } from '@/api/homepageQc'
import ChartCard from '@/components/chart/ChartCard.vue'

const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<HomepageQCStats | null>(null)
const cases = ref<HomepageQCCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)
const defectTypes = ref<Record<string, number>>({})
const defectRanking = ref<Array<{ type: string; count: number }>>([])

const chartRefs = {
  pieRef: ref<HTMLElement>(),
  barRef: ref<HTMLElement>(),
  typeRef: ref<HTMLElement>(),
}
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null
let typeChart: echarts.ECharts | null = null
const pieLoaded = ref(false)
const barLoaded = ref(false)
const typeLoaded = ref(false)
const pieOption = ref<any>(null)
const barOption = ref<any>(null)
const typeOption = ref<any>(null)

const noDefectRate = computed(() => {
  if (!stats.value?.overall?.total) return 0
  return Math.round(((stats.value.overall.total - stats.value.overall.total_defects) / stats.value.overall.total) * 100)
})

function scoreColor(s: number) {
  if (s >= 90) return '#10b981'
  if (s >= 80) return '#f59e0b'
  return '#ef4444'
}
function statusType(s: string) {
  if (s === '甲级') return 'success'
  if (s === '乙级') return 'warning'
  return 'danger'
}

function splitDefects(raw: string): void {
  if (!raw) return
  raw.split('；').forEach(d => {
    const t = d.trim()
    if (t) defectTypes.value[t] = (defectTypes.value[t] || 0) + 1
  })
}

function renderCharts() {
  const ov = stats.value?.overall || {}
  const deptStats = stats.value?.dept_stats || []
  const typeStats = stats.value?.type_stats || []

  // 更新排名
  defectRanking.value = Object.entries(defectTypes.value)
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10)

  // 缺陷类型饼图
  if (chartRefs.pieRef.value && !pieLoaded.value) {
    pieChart = echarts.init(chartRefs.pieRef.value)
    const pieData = Object.entries(defectTypes.value).map(([type, count]) => ({ name: type, value: count }))
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
      series: [{
        type: 'pie', radius: ['30%', '65%'], center: ['50%', '45%'],
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        label: { show: false },
        data: pieData.length ? pieData : [{ name: '暂无数据', value: 1 }],
        color: ['#ef4444', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6', '#06b6d4', '#ec4899', '#64748b'],
      }],
    })
    pieLoaded.value = true
  }

  // 科室横向柱图
  if (chartRefs.barRef.value && deptStats.length > 0 && !barLoaded.value) {
    barChart = echarts.init(chartRefs.barRef.value)
    barChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
      xAxis: { type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      yAxis: { type: 'category', data: deptStats.map((d: any) => d.dept_name), axisLabel: { fontSize: 11, color: '#64748b' } },
      series: [{
        name: '缺陷数', type: 'bar', barWidth: '50%',
        data: deptStats.map((d: any) => ({
          value: d.defects || 0,
          itemStyle: { color: d.defects > 20 ? '#ef4444' : d.defects > 10 ? '#f59e0b' : '#10b981', borderRadius: [0, 6, 6, 0] },
        })),
        label: { show: true, position: 'right', formatter: '{c}', fontSize: 11, color: '#64748b' },
      }],
    })
    barLoaded.value = true
  }

  // 质控类型双柱图
  if (chartRefs.typeRef.value && typeStats.length > 0 && !typeLoaded.value) {
    typeChart = echarts.init(chartRefs.typeRef.value)
    typeChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['质控份数', '缺陷数'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
      grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: typeStats.map((t: any) => t.qc_type), axisLabel: { color: '#64748b', fontSize: 11 } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      series: [
        { name: '质控份数', type: 'bar', barWidth: '30%', data: typeStats.map((t: any) => t.count), itemStyle: { color: '#5b6ef5', borderRadius: [4, 4, 0, 0] } },
        { name: '缺陷数', type: 'bar', barWidth: '30%', data: typeStats.map((t: any) => t.defects), itemStyle: { color: '#ef4444', borderRadius: [4, 4, 0, 0] } },
      ],
    })
    typeLoaded.value = true
  }
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getHomepageQCStats()
    stats.value = res
    defectTypes.value = {}
    // 聚合缺陷类型（从cases中逐条拆分）
    await nextTick()
    renderCharts()
  } finally {
    statsLoading.value = false
  }
}

async function loadCases() {
  loading.value = true
  try {
    const res = await getHomepageQCCases({
      page: page.value, page_size: pageSize.value,
    })
    cases.value = res.data
    total.value = res.total
    // 聚合缺陷类型
    defectTypes.value = {}
    cases.value.forEach(c => { if (c.defects) splitDefects(c.defects) })
  } finally {
    loading.value = false
  }
}

function handlePageChange(newPage: number) { page.value = newPage; loadCases() }
function handleSizeChange(newSize: number) { pageSize.value = newSize; page.value = 1; loadCases() }

function handleResize() {
  pieChart?.resize(); barChart?.resize(); typeChart?.resize()
}

onMounted(async () => {
  await Promise.all([loadStats(), loadCases()])
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  pieChart?.dispose(); barChart?.dispose(); typeChart?.dispose()
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.stat-card {
  border-radius: 12px !important;
  overflow: hidden;
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
}
.stat-card:hover { transform: translateY(-4px); box-shadow: 0 12px 28px rgba(30,41,59,0.12) !important; }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; }
.stat-value { font-size: 28px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.card-title { font-size: 15px; font-weight: 600; color: #1e293b; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }

.rank-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  font-size: 13px;
}
.rank-desc { width: 160px; color: #334155; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-count { width: 50px; text-align: right; color: #64748b; font-size: 12px; }
</style>
