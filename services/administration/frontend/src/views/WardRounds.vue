<template>
  <div class="ward-rounds-page">
    <!-- 统计卡片区 -->
    <el-row :gutter="16" v-loading="statsLoading">
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-blue">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(59,130,246,0.12)">
              <el-icon :size="28" color="#3b82f6"><User /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#3b82f6">{{ totalRounds }}</div>
              <div class="stat-label">查房总次数</div>
            </div>
          </div>
          <div class="stat-sub">三级查房全覆盖</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-green">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="28" color="#10b981"><Check /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ avgQuality }}</div>
              <div class="stat-label">平均质量分</div>
            </div>
          </div>
          <div class="stat-sub">记录质量评分</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-orange">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(245,158,11,0.12)">
              <el-icon :size="28" color="#f59e0b"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#f59e0b">{{ totalIssues }}</div>
              <div class="stat-label">存在问题记录</div>
            </div>
          </div>
          <div class="stat-sub">需跟进整改</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12" :lg="6">
        <el-card shadow="hover" class="stat-card stat-card-purple">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(139,92,246,0.12)">
              <el-icon :size="28" color="#8b5cf6"><FullScreen /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#8b5cf6">100%</div>
              <div class="stat-label">三级查房覆盖率</div>
            </div>
          </div>
          <div class="stat-sub">符合核心制度要求</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :xs="24" :lg="10">
        <el-card shadow="never">
          <template #header><span class="card-title">各级别查房执行情况</span></template>
          <div ref="chartRef" class="chart-box chart-lg"></div>
          <el-empty v-if="!chartLoaded && !statsLoading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="14">
        <el-card shadow="never">
          <template #header><span class="card-title">查房记录明细</span></template>
          <el-table v-loading="loading" :data="cases" stripe border size="small">
            <el-table-column type="index" label="序号" width="50" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
            <el-table-column prop="round_date" label="查房日期" width="110" sortable="custom" />
            <el-table-column prop="dept_name" label="科室" width="100" />
            <el-table-column prop="round_level" label="查房级别" width="180">
              <template #default="{ row }">
                <el-tag :color="levelColor(row.round_level)" effect="dark" size="small">{{ levelShort(row.round_level) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="doctor_name" label="查房医师" width="100" />
            <el-table-column prop="record_quality" label="质量分" width="90" sortable="custom">
              <template #default="{ row }">
                <span :style="{ color: qualityColor(row.record_quality), fontWeight:600 }">{{ row.record_quality }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="issues" label="存在问题" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.issues" style="color:#ef4444;font-size:12px">{{ row.issues }}</span>
                <span v-else style="color:#94a3b8;font-size:12px">无</span>
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{ row }">
                <el-tag type="success" size="small">{{ row.status }}</el-tag>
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
          <el-empty v-else-if="!loading" description="暂无查房记录" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { User, Check, Warning, FullScreen } from '@element-plus/icons-vue'
import { getWardRoundStats, getWardRoundCases, type WardRoundStats, type WardRoundCase } from '@/api/wardRounds'

const statsLoading = ref(false)
const loading = ref(false)
const stats = ref<WardRoundStats[]>([])
const cases = ref<WardRoundCase[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)
const sortField = ref('round_date')
const sortOrder = ref('DESC')
const chartRef = ref<HTMLElement>()
const chart = ref<echarts.ECharts | null>(null)
const chartLoaded = ref(false)

const totalRounds = computed(() => stats.value.reduce((s, r) => s + r.count, 0))
const totalIssues = computed(() => stats.value.reduce((s, r) => s + (r.issue_count || 0), 0))
const avgQuality = computed(() => {
  if (!stats.value.length) return 0
  return Math.round((stats.value.reduce((s, r) => s + (r.avg_quality || 0), 0) / stats.value.length) * 10) / 10
})

const levelColors: Record<string, string> = {
  '一级查房(住院医师)': '#10b981',
  '二级查房(主治医师)': '#3b82f6',
  '三级查房(主任/副主任医师)': '#8b5cf6',
}

function levelColor(level: string): string {
  return levelColors[level] || '#64748b'
}
function levelShort(level: string): string {
  return level.replace('(住院医师)', '').replace('(主治医师)', '').replace('(主任/副主任医师)', '')
}
function qualityColor(q: number): string {
  if (q >= 90) return '#10b981'
  if (q >= 80) return '#f59e0b'
  return '#ef4444'
}

async function loadStats() {
  statsLoading.value = true
  try {
    const res = await getWardRoundStats()
    stats.value = res || []
    await nextTick()
    renderChart()
  } finally {
    statsLoading.value = false
  }
}

async function loadCases() {
  loading.value = true
  try {
    const res = await getWardRoundCases({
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

function renderChart() {
  if (!chartRef.value) return
  if (!chart.value) chart.value = echarts.init(chartRef.value)
  chart.value.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['查房次数', '平均质量分'], bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: {
      type: 'category',
      data: stats.value.map(s => s.round_level.substring(0, s.round_level.indexOf('('))),
    },
    yAxis: [
      { type: 'value', name: '次数' },
      { type: 'value', name: '质量分', min: 70, max: 100 },
    ],
    series: [
      {
        name: '查房次数', type: 'bar', barWidth: '35%',
        data: stats.value.map(s => s.count),
        itemStyle: { color: '#3b82f6', borderRadius: [6, 6, 0, 0] },
        label: { show: true, position: 'top' },
      },
      {
        name: '平均质量分', type: 'line', yAxisIndex: 1, smooth: true,
        data: stats.value.map(s => Math.round((s.avg_quality || 0) * 10) / 10),
        lineStyle: { width: 3, color: '#10b981' },
        itemStyle: { color: '#10b981' },
        symbolSize: 8,
      },
    ],
  })
  chartLoaded.value = true
}

function handlePageChange(newPage: number) { page.value = newPage; loadCases() }
function handleSizeChange(newSize: number) { pageSize.value = newSize; page.value = 1; loadCases() }
function handleSortChange({ prop, order }: { prop: string; order: string }) {
  sortField.value = prop || 'round_date'
  sortOrder.value = order === 'ascending' ? 'ASC' : 'DESC'
  loadCases()
}

onMounted(() => { Promise.all([loadStats(), loadCases()]) })
watch(() => stats.value.length, () => { nextTick(() => renderChart()) })
const handleResize = () => chart.value?.resize()
window.addEventListener('resize', handleResize)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart.value?.dispose(); chart.value = null
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.chart-box { width: 100%; height: 280px; }
.chart-lg { height: 300px; }
.card-title { font-size: 14px; font-weight: 600; color: #1e293b; }
.stat-card { border-radius: 10px; overflow: hidden; transition: transform 0.2s; }
.stat-card:hover { transform: translateY(-2px); }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; min-width: 0; }
.stat-value { font-size: 26px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.stat-sub { font-size: 11px; color: #cbd5e1; margin-top: 8px; padding-top: 8px; border-top: 1px solid #f1f5f9; }
</style>
