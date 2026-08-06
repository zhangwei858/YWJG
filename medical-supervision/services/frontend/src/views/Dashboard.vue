<template>
  <div class="dashboard">
    <div class="dash-welcome">
      <span class="welcome-text">欢迎回来，{{ auth.user?.real_name || '用户' }}（{{ auth.user?.role_name || '' }}）</span>
      <span class="welcome-date">{{ currentDate }}</span>
    </div>

    <!-- 统计卡片：待审批/资质预警/督导任务/不良事件 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6" v-for="card in statCards" :key="card.code">
        <div
          class="stat-card"
          :style="{ background: card.bg }"
          @click="card.onClick && card.onClick()"
        >
          <div class="stat-icon">
            <el-icon :size="32" color="#fff"><component :is="card.icon" /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ card.value }}</div>
            <div class="stat-title">{{ card.title }}</div>
            <div class="stat-unit">{{ card.unit }}</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="mt-md">
      <!-- 质量指标趋势 -->
      <el-col :span="14">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>质量指标趋势</span>
              <el-select v-model="trendIndicator" size="small" style="width: 180px" @change="loadTrend">
                <el-option
                  v-for="ind in qualityIndicators"
                  :key="ind.indicator_code"
                  :label="ind.indicator_name"
                  :value="ind.indicator_code"
                />
              </el-select>
            </div>
          </template>
          <div ref="trendChartRef" style="height: 260px" v-loading="loadingTrend"></div>
          <div class="trend-summary">
            <el-tag size="small" :type="trendStatus.type">{{ trendStatus.text }}</el-tag>
            <span class="trend-value">{{ trendStatus.value }}</span>
          </div>
        </el-card>

        <el-card shadow="never" class="mt-md">
          <template #header>
            <div class="card-header">
              <span>最近预警通知</span>
              <el-button size="small" text @click="router.push('/incidents')">查看全部 →</el-button>
            </div>
          </template>
          <div class="alert-list" v-loading="loadingAlerts">
            <div v-if="alerts.length === 0" class="empty-alert">暂无预警</div>
            <div
              v-for="alert in alerts.slice(0, 5)"
              :key="alert.alert_id"
              class="alert-item"
              @click="router.push(alert.link)"
            >
              <el-tag :type="alert.severity === 'urgent' ? 'danger' : alert.severity === 'warning' ? 'warning' : 'info'" size="small">
                {{ alert.severity === 'urgent' ? '紧急' : alert.severity === 'warning' ? '警告' : '提醒' }}
              </el-tag>
              <span class="alert-title">{{ alert.title }}</span>
              <span class="alert-time">{{ alert.created_at?.slice(0, 10) }}</span>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="10">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>快捷操作</span>
            </div>
          </template>
          <div class="quick-actions">
            <div
              v-for="action in quickActions"
              :key="action.code"
              class="action-item"
              @click="router.push(action.path)"
            >
              <el-icon :size="24" :color="action.color"><component :is="action.icon" /></el-icon>
              <div class="action-title">{{ action.title }}</div>
            </div>
          </div>
        </el-card>

        <el-card shadow="never" class="mt-md">
          <template #header>
            <div class="card-header">
              <span>待办事项</span>
              <el-button size="small" text @click="router.push('/credentials/approval')">查看全部 →</el-button>
            </div>
          </template>
          <div class="task-list" v-loading="loadingTasks">
            <div v-if="tasks.length === 0" class="empty-task">暂无待办</div>
            <div
              v-for="task in tasks.slice(0, 5)"
              :key="task.task_id"
              class="task-item"
              @click="router.push(task.link)"
            >
              <el-tag :type="task.priority === 'urgent' ? 'danger' : task.priority === 'high' ? 'warning' : 'info'" size="small">
                {{ task.priority === 'urgent' ? '紧急' : task.priority === 'high' ? '高' : '普通' }}
              </el-tag>
              <span class="task-title">{{ task.title }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 全局搜索组件 -->
    <GlobalSearch ref="globalSearchRef" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import {
  getDashboardOverview,
  getPendingTasks,
  getAlerts,
  getQuickActions,
  type StatCard as StatCardType,
  type QuickAction,
  type PendingTask,
  type AlertItem,
} from '@/api/dashboard'
import { listQualityIndicators, getQualityTrends, type QualityIndicator } from '@/api/quality'
import GlobalSearch from '@/components/GlobalSearch.vue'
import { Search, User, Warning, View, ChatDotRound, Bell, DocumentChecked, FirstAidKit, Calendar } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const router = useRouter()
const auth = useAuthStore()

// 时间
const currentDate = ref('')
function updateDate() {
  currentDate.value = new Date().toLocaleDateString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit', weekday: 'long',
  })
}

// 统计卡片
const statCards = computed<StatCardType[]>(() => {
  const base: StatCardType[] = overview.value?.stat_cards || []
  if (base.length === 4) return base as StatCardType[]
  // fallback when API not yet loaded
  return [
    { code: 'pending', title: '待审批', value: 0, unit: '件', color: '#1A73E8', bg: 'linear-gradient(135deg, #1A73E8 0%, #0d47a1 100%)', icon: 'DocumentChecked' },
    { code: 'expiring', title: '资质预警', value: 0, unit: '条', color: '#FAAD14', bg: 'linear-gradient(135deg, #FAAD14 0%, #c4810a 100%)', icon: 'Warning' },
    { code: 'rectify', title: '督导整改', value: 0, unit: '件', color: '#FF4D4F', bg: 'linear-gradient(135deg, #FF4D4F 0%, #c42a2b 100%)', icon: 'View' },
    { code: 'incident', title: '不良事件', value: 0, unit: '条', color: '#722ED1', bg: 'linear-gradient(135deg, #722ED1 0%, #4a1a8a 100%)', icon: 'ChatDotRound' },
  ]
})

// 全局搜索
const globalSearchRef = ref<InstanceType<typeof GlobalSearch>>()

// 数据
const overview = ref<any>(null)
const qualityIndicators = ref<QualityIndicator[]>([])
const trendIndicator = ref<string>('')
const alerts = ref<AlertItem[]>([])
const tasks = ref<PendingTask[]>([])
const quickActions = ref<QuickAction[]>([])
const loadingTrend = ref(false)
const loadingAlerts = ref(false)
const loadingTasks = ref(false)
let trendChart: echarts.ECharts | null = null

const trendChartRef = ref<HTMLElement>()
const trendStatus = ref<{ type: string; text: string; value: string }>({ type: 'success', text: '趋势稳定', value: '' })

async function loadOverview() {
  try {
    const res: any = await getDashboardOverview()
    overview.value = res
  } catch {
    // 非阻塞
  }
}

async function loadQuickActions() {
  try {
    const res: any = await getQuickActions()
    quickActions.value = res || []
  } catch {
    // 非阻塞
  }
}

async function loadTrend() {
  if (!trendIndicator.value) return
  loadingTrend.value = true
  try {
    const res: any = await getQualityTrends({ indicator_code: trendIndicator.value, months: 6 })
    renderTrendChart(res)
  } finally {
    loadingTrend.value = false
  }
}

function renderTrendChart(data: any) {
  if (!trendChartRef.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }
  if (!data || !data.points?.length) {
    trendChart.clear()
    trendStatus.value = { type: 'info', text: '暂无数据', value: '' }
    return
  }
  const months = data.points.map((p: any) => p.month)
  const values = data.points.map((p: any) => p.avg_value)
  const latest = values[values.length - 1]
  const prev = values[values.length - 2]
  const change = prev ? ((latest - prev) / prev * 100).toFixed(1) : '0'
  const isUp = latest >= prev
  trendStatus.value = {
    type: isUp ? 'success' : 'danger',
    text: isUp ? '较上期上升' : '较上期下降',
    value: `${latest}${data.unit} (环比${isUp ? '+' : ''}${change}%)`,
  }
  const series: any[] = [
    {
      name: '平均值',
      type: 'line',
      data: values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 2 },
      itemStyle: { color: '#1A73E8' },
    },
  ]
  if (data.threshold_low !== null || data.threshold_high !== null) {
    if (data.threshold_low !== null) {
      series.push({
        name: '下限', type: 'line', data: months.map(() => data.threshold_low),
        lineStyle: { width: 1, type: 'dashed' }, itemStyle: { color: '#FF4D4F' }, symbol: 'none',
      })
    }
    if (data.threshold_high !== null) {
      series.push({
        name: '上限', type: 'line', data: months.map(() => data.threshold_high),
        lineStyle: { width: 1, type: 'dashed' }, itemStyle: { color: '#FAAD14' }, symbol: 'none',
      })
    }
  }
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['平均值'], bottom: 0 },
    grid: { left: 50, right: 20, top: 10, bottom: 35 },
    xAxis: { type: 'category', data: months, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value', name: data.unit },
    series,
  }, true)
}

async function loadAlerts() {
  loadingAlerts.value = true
  try {
    const res: any = await getAlerts({ limit: 10 })
    alerts.value = res || []
  } finally {
    loadingAlerts.value = false
  }
}

async function loadTasks() {
  loadingTasks.value = true
  try {
    const res: any = await getPendingTasks({ limit: 10 })
    tasks.value = res || []
  } finally {
    loadingTasks.value = false
  }
}

async function loadIndicators() {
  try {
    const res: any = await listQualityIndicators({ is_active: 1 })
    qualityIndicators.value = (res || []) as QualityIndicator[]
    if (qualityIndicators.value.length > 0) {
      trendIndicator.value = qualityIndicators.value[0].indicator_code
      await loadTrend()
    }
  } catch {
    // 非阻塞
  }
}

onMounted(() => {
  updateDate()
  setInterval(updateDate, 60000)
  loadOverview()
  loadIndicators()
  loadAlerts()
  loadTasks()
  loadQuickActions()
  window.addEventListener('resize', handleResize)
})

function handleResize() {
  trendChart?.resize()
}

onUnmounted(() => {
  trendChart?.dispose()
  trendChart = null
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.dash-welcome {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.welcome-text {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}
.welcome-date {
  font-size: 13px;
  color: var(--text-secondary);
}
.stat-row {
  margin-bottom: 0;
}
.stat-card {
  padding: 20px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  gap: 16px;
  color: #fff;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
}
.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
}
.stat-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
}
.stat-content {
  flex: 1;
}
.stat-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}
.stat-title {
  font-size: 13px;
  opacity: 0.9;
}
.stat-unit {
  font-size: 12px;
  opacity: 0.7;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.trend-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 13px;
}
.trend-value {
  font-weight: 600;
  color: var(--text-primary);
}
.alert-list, .task-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 280px;
  overflow-y: auto;
}
.alert-item, .task-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--bg-hover);
  cursor: pointer;
  transition: background 0.15s;
  font-size: 13px;
}
.alert-item:hover, .task-item:hover {
  background: var(--bg-active);
}
.alert-title, .task-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-primary);
}
.alert-time {
  font-size: 11px;
  color: var(--text-secondary);
  flex-shrink: 0;
}
.quick-actions {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}
.action-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 16px 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.2s;
}
.action-item:hover {
  background: var(--bg-hover);
}
.action-title {
  font-size: 12px;
  color: var(--text-primary);
  text-align: center;
}
.empty-alert, .empty-task {
  text-align: center;
  padding: 20px 0;
  color: var(--text-secondary);
  font-size: 13px;
}
</style>
