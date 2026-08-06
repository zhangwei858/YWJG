<template>
  <div class="leader-dashboard">
    <div class="dash-header">
      <h2 class="dash-title">医院医务监管 · 院领导驾驶舱</h2>
      <div class="dash-meta">
        <span class="dash-time">{{ currentTime }}</span>
        <span class="dash-auto-refresh">自动刷新 60s</span>
      </div>
    </div>

    <!-- 核心KPI -->
    <el-row :gutter="16" class="kpi-row">
      <el-col :span="8">
        <div class="kpi-card kpi-blue">
          <div class="kpi-label">在职医师总数</div>
          <div class="kpi-value">{{ kpi.total_physicians }}</div>
          <div class="kpi-unit">人</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="kpi-card kpi-green">
          <div class="kpi-label">资质合规率</div>
          <div class="kpi-value">{{ kpi.credential_compliance_rate }}%</div>
          <div class="kpi-unit">达标</div>
        </div>
      </el-col>
      <el-col :span="8">
        <div class="kpi-card kpi-orange">
          <div class="kpi-label">本月督导合格率</div>
          <div class="kpi-value">{{ kpi.supervision_pass_rate }}%</div>
          <div class="kpi-unit">达标</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt-md">
      <!-- 资质到期预警 -->
      <el-col :span="6">
        <el-card shadow="never" class="alert-card">
          <template #header>
            <div class="card-title">
              <el-icon color="#FF4D4F"><Warning /></el-icon>
              <span>资质到期预警</span>
            </div>
          </template>
          <div class="alert-item alert-urgent">
            <el-icon color="#FF4D4F"><CircleClose /></el-icon>
            <span>紧急</span>
            <el-tag type="danger" size="small" class="ml-auto">{{ credentialAlerts.urgent }} 条</el-tag>
          </div>
          <div class="alert-item alert-warning">
            <el-icon color="#FAAD14"><Medal /></el-icon>
            <span>警告</span>
            <el-tag type="warning" size="small" class="ml-auto">{{ credentialAlerts.warning }} 条</el-tag>
          </div>
          <div class="alert-item alert-notice">
            <el-icon color="#1A73E8"><InfoFilled /></el-icon>
            <span>提醒</span>
            <el-tag size="small" class="ml-auto">{{ credentialAlerts.notice }} 条</el-tag>
          </div>
        </el-card>
      </el-col>

      <!-- 不良事件趋势 -->
      <el-col :span="9">
        <el-card shadow="never">
          <template #header>
            <div class="card-title">
              <el-icon color="#722ED1"><TrendCharts /></el-icon>
              <span>不良事件趋势（近6月）</span>
            </div>
          </template>
          <div ref="incidentChartRef" style="height: 240px"></div>
        </el-card>
      </el-col>

      <!-- 科室质量排名 -->
      <el-col :span="9">
        <el-card shadow="never">
          <template #header>
            <div class="card-title">
              <el-icon color="#00A870"><Ranking /></el-icon>
              <span>科室质量排名</span>
            </div>
          </template>
          <el-table :data="deptRanking" stripe size="small" style="font-size: 13px">
            <el-table-column label="排名" width="50" align="center">
              <template #default="{ $index }">
                <el-tag :type="$index < 3 ? 'danger' : 'info'" size="small" round>{{ $index + 1 }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="dept_name" label="科室" min-width="100" />
            <el-table-column prop="pass_rate" label="合格率" width="80" align="right">
              <template #default="{ row }">
                <span :class="row.pass_rate >= 90 ? 'text-normal' : 'text-warning'">{{ row.pass_rate }}%</span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>

    <!-- 核心制度执行趋势 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-title">
          <el-icon color="#1A73E8"><DataLine /></el-icon>
          <span>核心制度执行趋势（近6月）</span>
        </div>
      </template>
      <div ref="coreTrendChartRef" style="height: 280px"></div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { getLeaderDashboard, type LeaderDashboard, type CredentialAlerts, type LeaderKPI } from '@/api/dashboard'
import * as echarts from 'echarts'
import { Warning, CircleClose, InfoFilled, TrendCharts, Medal, DataLine } from '@element-plus/icons-vue'

const kpi = ref<LeaderKPI>({ total_physicians: 0, credential_compliance_rate: 0, supervision_pass_rate: 0 })
const credentialAlerts = ref<CredentialAlerts>({ urgent: 0, warning: 0, notice: 0 })
const deptRanking = ref<any[]>([])
const coreTrendData = ref<any>({ months: [], series: [] })
const currentTime = ref('')
const incidentChartRef = ref<HTMLElement>()
const coreTrendChartRef = ref<HTMLElement>()
let incidentChart: echarts.ECharts | null = null
let coreTrendChart: echarts.ECharts | null = null

async function loadData() {
  try {
    const res: any = await getLeaderDashboard()
    const data = res
    if (!data) return
    kpi.value = data.kpi
    credentialAlerts.value = data.credential_alerts
    deptRanking.value = data.dept_ranking || []
    coreTrendData.value = data.core_system_trend
    renderIncidentChart(data.incident_trend || [])
    renderCoreTrendChart(data.core_system_trend)
  } catch {
    // 非阻塞
  }
}

function renderIncidentChart(trend: Array<{ month: string; count: number; severe_count: number }>) {
  if (!incidentChartRef.value) return
  if (!incidentChart) {
    incidentChart = echarts.init(incidentChartRef.value)
  }
  if (!trend.length) {
    incidentChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 50, right: 20, top: 10, bottom: 30 },
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: [],
    })
    return
  }
  incidentChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['总数', '严重事件'], bottom: 0 },
    grid: { left: 50, right: 20, top: 10, bottom: 35 },
    xAxis: { type: 'category', data: trend.map((t: any) => t.month) },
    yAxis: { type: 'value' },
    series: [
      { name: '总数', type: 'bar', data: trend.map((t: any) => t.count), itemStyle: { color: '#722ED1' } },
      { name: '严重事件', type: 'bar', data: trend.map((t: any) => t.severe_count), itemStyle: { color: '#FF4D4F' } },
    ],
  }, true)
}

function renderCoreTrendChart(data: any) {
  if (!coreTrendChartRef.value) return
  if (!coreTrendChart) {
    coreTrendChart = echarts.init(coreTrendChartRef.value)
  }
  if (!data || !data.series?.length) {
    coreTrendChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: 50, right: 20, top: 10, bottom: 30 },
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: [],
    })
    return
  }
  const months = data.months || []
  const series = data.series.map((s: any, i: number) => ({
    name: s.check_type_name,
    type: 'line',
    data: s.points.map((p: any) => p.count),
    smooth: true,
    symbol: 'circle',
    symbolSize: 6,
    lineStyle: { width: 2 },
    itemStyle: { color: ['#1A73E8', '#00A870', '#FAAD14', '#FF4D4F', '#722ED1', '#13C2C2'][i % 6] },
  }))
  coreTrendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: data.series.map((s: any) => s.check_type_name), bottom: 0 },
    grid: { left: 50, right: 20, top: 10, bottom: 40 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value' },
    series,
  }, true)
}

// 更新时间
function updateTime() {
  const now = new Date()
  currentTime.value = now.toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  })
}

onMounted(() => {
  loadData()
  updateTime()
  // 每60秒自动刷新
  setInterval(() => {
    updateTime()
    loadData()
  }, 60000)
  window.addEventListener('resize', handleResize)
})

function handleResize() {
  incidentChart?.resize()
  coreTrendChart?.resize()
}

onUnmounted(() => {
  incidentChart?.dispose()
  coreTrendChart?.dispose()
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.leader-dashboard {
  padding: 24px;
  background: linear-gradient(135deg, #0a1628 0%, #1a2744 100%);
  min-height: 100vh;
  color: #fff;
}
.dash-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}
.dash-title {
  font-size: 24px;
  font-weight: 700;
  margin: 0;
  color: #fff;
  letter-spacing: 2px;
}
.dash-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 14px;
  color: rgba(255,255,255,0.7);
}
.dash-auto-refresh {
  font-size: 12px;
  padding: 2px 8px;
  border: 1px solid rgba(255,255,255,0.3);
  border-radius: 10px;
}
.kpi-row {
  margin-bottom: 0;
}
.kpi-card {
  padding: 24px;
  border-radius: 12px;
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}
.kpi-blue { background: linear-gradient(135deg, #1A73E8 0%, #0d47a1 100%); }
.kpi-green { background: linear-gradient(135deg, #00A870 0%, #007a52 100%); }
.kpi-orange { background: linear-gradient(135deg, #FAAD14 0%, #c4810a 100%); }
.kpi-label { font-size: 14px; opacity: 0.9; margin-bottom: 8px; }
.kpi-value { font-size: 42px; font-weight: 700; line-height: 1; }
.kpi-unit { font-size: 13px; opacity: 0.8; margin-top: 8px; }
.card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}
.alert-card :deep(.el-card__header) {
  padding: 12px 16px;
}
.alert-card :deep(.el-card__body) {
  padding: 8px 16px;
}
.alert-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--border-color);
  font-size: 14px;
}
.alert-item:last-child { border-bottom: none; }
.ml-auto { margin-left: auto; }
.text-normal { color: #00A870; font-weight: 600; }
.text-warning { color: #FF4D4F; font-weight: 600; }
</style>
