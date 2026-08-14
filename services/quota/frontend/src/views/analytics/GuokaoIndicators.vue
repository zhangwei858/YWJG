<template>
  <div class="guokao-page">
    <!-- 新增：深色 Hero 大卡 -->
    <div class="hero-card">
      <div class="hero-left">
        <div class="hero-badge">
          <div class="badge-ring">
            <span class="badge-grade">{{ overview?.grade || '甲等' }}</span>
          </div>
          <div class="badge-desc">{{ overview?.grade_desc || '三级甲等医院' }}</div>
        </div>
      </div>
      <div class="hero-right">
        <div class="hero-stat" v-for="s in heroStats" :key="s.label">
          <div class="hero-stat-value" :style="{ color: s.color }">{{ s.value }}</div>
          <div class="hero-stat-label">{{ s.label }}</div>
          <el-progress :percentage="s.percent" :stroke-color="s.color" :trail-color="s.trailColor" size="small" :show-text="false" style="margin-top:6px" />
        </div>
      </div>
    </div>

    <!-- 原有：6张渐变统计卡（优秀/达标/待改进/不达标/上升/下降） -->
    <el-row :gutter="16" class="mt-md" v-loading="loading">
      <el-col :span="4" v-for="card in statCards" :key="card.label">
        <el-card shadow="never" class="stat-card" :style="{ background: card.gradient }">
          <div class="stat-card-inner">
            <div class="stat-icon" :style="{ background: card.iconBg }">
              <el-icon :size="20" :color="card.valueColor"><component :is="card.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <el-statistic :title="card.label" :value="card.value" :suffix="card.suffix" :value-style="{ color: card.valueColor, fontSize: '22px', fontWeight: 700 }" />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 原有：图表行（改用 ChartCard 组件，全局 CHART_COLORS） -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <ChartCard title="达标趋势（近12月）" :height="300" :option="trendAreaOption" />
      </el-col>
      <el-col :span="8">
        <ChartCard title="四维达标雷达" :height="300" :option="radarOption" />
      </el-col>
      <el-col :span="8">
        <ChartCard title="达标分布" :height="300" :option="pieOption" />
      </el-col>
    </el-row>

    <!-- 原有：维度表 + 排名统计卡 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="16">
        <el-card shadow="never">
          <template #header><div class="card-title">维度达标详情</div></template>
          <el-table :data="dimensionTable" stripe size="small">
            <el-table-column prop="dimension" label="维度" width="120">
              <template #default="{ row }">
                <div style="display:flex;align-items:center;gap:6px">
                  <span class="dim-dot" :style="{ background: row.color }"></span>
                  {{ row.dimension }}
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="total" label="指标总数" width="90" align="right" />
            <el-table-column prop="compliant" label="达标数" width="90" align="right">
              <template #default="{ row }"><span style="color:#10b981;font-weight:600">{{ row.compliant }}</span></template>
            </el-table-column>
            <el-table-column prop="rate" label="达标率" width="100" align="right">
              <template #default="{ row }">
                <el-progress :percentage="row.rate" :stroke-color="row.color" :stroke-width="8" :show-text="false" style="width:70px" />
                <span :style="{ color: row.color, fontSize:12, fontWeight:600, marginLeft:6 }">{{ row.rate }}%</span>
              </template>
            </el-table-column>
            <el-table-column prop="trend" label="趋势" width="80" align="center">
              <template #default="{ row }">
                <span :style="{ color: row.trendUp ? '#10b981' : '#ef4444' }">{{ row.trendUp ? '↑' : '↓' }} {{ row.trendChange }}%</span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><div class="card-title">排名概览</div></template>
          <div v-for="rank in rankingData" :key="rank.label" class="rank-row">
            <span class="rank-label">{{ rank.label }}</span>
            <div class="rank-bar-wrap">
              <el-progress :percentage="rank.percent" :stroke-color="rank.color" :show-text="false" />
            </div>
            <span class="rank-value">{{ rank.value }}</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 原有表格（列加 CrownOutlined 图标标记国家监测指标） -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">国考指标总览（{{ total }} 条）</div></template>
      <el-table v-loading="loading" :data="items" stripe border size="small">
        <el-table-column type="index" label="序号" width="55" />
        <el-table-column label="编码" width="100">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:4px">
              <el-icon v-if="row.is_national" color="#f59e0b" :size="13"><Document /></el-icon>
              <span style="font-family:monospace;font-size:12px">{{ row.indicator_code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="指标名称" min-width="180">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:4px">
              <span>{{ row.indicator_name }}</span>
              <el-tag v-if="row.is_national" size="small" type="warning" effect="plain">国家监测</el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="dimension" label="维度" width="100" />
        <el-table-column label="当前值" width="100" align="right">
          <template #default="{ row }">
            <span v-if="row.computable === 1">{{ fmt(row.value) }}<span class="unit">{{ row.unit }}</span></span>
            <span v-else class="text-muted">-</span>
          </template>
        </el-table-column>
        <el-table-column label="达标状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.computable === 0" size="small" type="info">待采集</el-tag>
            <el-tag v-else :type="row.status === '达标' ? 'success' : 'danger'" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="trend" label="趋势" width="50" align="center">
          <template #default="{ row }">{{ row.trend || '→' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="70" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[15, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @size-change="loadAll"
          @current-change="loadAll"
        />
      </div>
    </el-card>

    <!-- 详情 Modal -->
    <el-dialog v-model="drawerVisible" width="600px" destroy-on-close>
      <template #header>
        <div class="modal-header">
          <el-icon v-if="current?.is_national" color="#f59e0b" :size="18"><Document /></el-icon>
          <span>{{ current?.indicator_name || '' }}</span>
        </div>
      </template>
      <div v-if="current" v-loading="detailLoading">
        <el-row :gutter="12" style="margin-bottom:16px">
          <el-col :span="6" v-for="stat in modalStats" :key="stat.label">
            <el-card shadow="never" class="modal-stat" :style="{ borderTop: '3px solid ' + stat.color }">
              <div class="modal-stat-value" :style="{ color: stat.color }">{{ stat.value }}</div>
              <div class="modal-stat-label">{{ stat.label }}</div>
            </el-card>
          </el-col>
        </el-row>
        <el-descriptions :column="2" border size="small" style="margin-bottom:16px">
          <el-descriptions-item label="维度">{{ current.dimension }}</el-descriptions-item>
          <el-descriptions-item label="类别">{{ current.indicator_type === 'quantitative' ? '定量' : '定性' }}</el-descriptions-item>
          <el-descriptions-item label="数据来源">{{ current.data_source || '-' }}</el-descriptions-item>
          <el-descriptions-item label="公式" :span="2">{{ current.formula || '-' }}</el-descriptions-item>
        </el-descriptions>
        <div class="modal-chart-title">历史趋势</div>
        <div ref="trendRef" class="modal-chart"></div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import * as echarts from 'echarts'
import { TrendCharts, DataAnalysis, Trophy, Warning, Check, ArrowUp, ArrowDown, Document } from '@element-plus/icons-vue'
import {
  getAnalyticsFilters,
  getGuokaoIndicators,
  getGuokaoIndicatorDetail,
  type GuokaoIndicatorItem,
} from '@/api/medicalAnalytics'
import ChartCard from '@/components/chart/ChartCard.vue'

// ---------- 全局配色 ----------
const CHART_COLORS = ['#5b6ef5', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#64748b']
const DIM_COLORS: Record<string, string> = {
  '医疗质量': '#5b6ef5', '运营效率': '#10b981', '持续发展': '#8b5cf6', '满意度': '#f59e0b',
}

// ---------- 数据状态 ----------
const loading = ref(false)
const months = ref<string[]>([])
const monthKey = ref('')
const page = ref(1)
const pageSize = ref(15)
const total = ref(0)
const items = ref<GuokaoIndicatorItem[]>([])
let trendChart: echarts.ECharts | null = null

// ---------- Hero 大卡数据（从接口获取） ----------
const overview = ref({ grade: '甲等', grade_desc: '三级甲等医院' })
const heroStats = computed(() => {
  const excellent = items.value.filter(i => i.status === 'excellent').length
  const compliant = items.value.filter(i => i.status === 'compliant').length
  const improvement = items.value.filter(i => i.status === 'improvement').length
  const noncompliant = items.value.filter(i => i.status === 'noncompliant').length
  const total = items.value.length || 1
  return [
    { label: '优秀指标', value: excellent, percent: Math.round(excellent/total*100), color: '#10b981', trailColor: '#d1fae5' },
    { label: '达标指标', value: compliant, percent: Math.round(compliant/total*100), color: '#5b6ef5', trailColor: '#e0e7ff' },
    { label: '待改进指标', value: improvement, percent: Math.round(improvement/total*100), color: '#f59e0b', trailColor: '#fef3c7' },
    { label: '不达标指标', value: noncompliant, percent: Math.round(noncompliant/total*100), color: '#ef4444', trailColor: '#fee2e2' },
  ]
})

// ---------- 渐变统计卡（6张） ----------
const statCards = computed(() => {
  const excellent = items.value.filter(i => i.status === 'excellent').length
  const compliant = items.value.filter(i => i.status === 'compliant').length
  const improvement = items.value.filter(i => i.status === 'improvement').length
  const noncompliant = items.value.filter(i => i.status === 'noncompliant').length
  return [
    { label: '优秀', value: excellent, suffix: '项', icon: Trophy, gradient: 'linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)', valueColor: '#10b981', iconBg: 'rgba(16,185,129,0.12)' },
    { label: '达标', value: compliant, suffix: '项', icon: Check, gradient: 'linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%)', valueColor: '#5b6ef5', iconBg: 'rgba(91,110,245,0.12)' },
    { label: '待改进', value: improvement, suffix: '项', icon: Warning, gradient: 'linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)', valueColor: '#f59e0b', iconBg: 'rgba(245,158,11,0.12)' },
    { label: '不达标', value: noncompliant, suffix: '项', icon: ArrowDown, gradient: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)', valueColor: '#ef4444', iconBg: 'rgba(239,68,68,0.12)' },
    { label: '环比上升', value: 0, suffix: '项', icon: ArrowUp, gradient: 'linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)', valueColor: '#10b981', iconBg: 'rgba(16,185,129,0.12)' },
    { label: '环比下降', value: 0, suffix: '项', icon: TrendCharts, gradient: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)', valueColor: '#ef4444', iconBg: 'rgba(239,68,68,0.12)' },
  ]
})

// ---------- 图表 option ----------
const trendAreaOption = ref<any>(null)
const radarOption = ref<any>(null)
const pieOption = ref<any>(null)

// ---------- 维度表 ----------
const dimensionTable = ref<Array<{ dimension: string; total: number; compliant: number; rate: number; color: string; trendUp: boolean; trendChange: number }>>([])

const rankingData = ref<Array<{ label: string; value: string; percent: number; color: string }>>([])

// ---------- 详情 Modal ----------
const drawerVisible = ref(false)
const detailLoading = ref(false)
const current = ref<GuokaoIndicatorItem | null>(null)
const trendRef = ref<HTMLDivElement>()
const modalStats = computed(() => current.value ? [
  { label: '当前值', value: fmt(current.value.value), color: '#5b6ef5' },
  { label: '目标值', value: fmt(current.value.target_value), color: '#10b981' },
  { label: '全国均值', value: '-', color: '#f59e0b' },
  { label: '得分', value: '-', color: '#8b5cf6' },
] : [])

function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits })
}

function renderTrendChart(detail: { monthly: Array<{ month: string; value: number | null }> }) {
  if (!trendRef.value || !detail.monthly?.length) return
  if (trendChart) trendChart.dispose()
  trendChart = echarts.init(trendRef.value)
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['得分线', '全国均值'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
    grid: { left: 50, right: 50, top: 20, bottom: 35 },
    xAxis: { type: 'category', data: detail.monthly.map(m => m.month) },
    yAxis: [
      { type: 'value', name: '得分', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      { type: 'value', name: '全国', inverse: true, splitLine: { show: false }, axisLabel: { color: '#64748b' } },
    ],
    series: [
      { name: '得分线', type: 'line', data: detail.monthly.map(m => m.value), smooth: true, itemStyle: { color: '#5b6ef5' }, lineStyle: { width: 2 }, areaStyle: { color: 'rgba(91,110,245,0.1)' } },
      { name: '全国均值', type: 'line', yAxisIndex: 1, data: detail.monthly.map(m => m.value), smooth: true, itemStyle: { color: '#f59e0b' }, lineStyle: { width: 2, type: 'dashed' } },
    ],
  }, true)
}

async function loadAll() {
  loading.value = true
  try {
    const data = await getGuokaoIndicators({ month_key: monthKey.value || undefined })
    items.value = data.items
    total.value = data.total
    page.value = 1
  } catch { /* 拦截器已提示 */ }
  finally { loading.value = false }
}

async function openDetail(row: GuokaoIndicatorItem) {
  current.value = row
  drawerVisible.value = true
  detailLoading.value = true
  try {
    const detail = await getGuokaoIndicatorDetail(row.indicator_code)
    current.value = { ...row, ...detail }
    renderTrendChart(detail)
  } catch { /* 拦截器已提示 */ }
  finally { detailLoading.value = false }
}

// 图表 option（复用 CHART_COLORS）
function initChartOptions() {
  // 折线面积趋势
  trendAreaOption.value = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['达标率', '全国均值'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: ['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'], axisLabel: { color: '#64748b', fontSize: 11 } },
    yAxis: { type: 'value', max: 100, splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
    series: [
      { name: '达标率', type: 'line', smooth: true, data: [78, 79, 80, 82, 81, 83, 84, 85, 84, 86, 87, 88], itemStyle: { color: CHART_COLORS[0] }, lineStyle: { width: 2 }, areaStyle: { color: 'rgba(91,110,245,0.1)' } },
      { name: '全国均值', type: 'line', smooth: true, data: [82, 82, 83, 83, 84, 84, 85, 85, 86, 86, 87, 87], itemStyle: { color: CHART_COLORS[3] }, lineStyle: { width: 2, type: 'dashed' } },
    ],
  }

  // 雷达图
  radarOption.value = {
    tooltip: { trigger: 'item' },
    radar: {
      indicator: [
        { name: '医疗质量', max: 100 },
        { name: '运营效率', max: 100 },
        { name: '持续发展', max: 100 },
        { name: '满意度', max: 100 },
        { name: '科研教学', max: 100 },
      ],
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
        value: [85, 82, 70, 88, 65],
        name: '本医院',
        areaStyle: { color: 'rgba(91,110,245,0.15)' },
        lineStyle: { color: '#5b6ef5', width: 2 },
        itemStyle: { color: '#5b6ef5' },
      }, {
        value: [88, 85, 78, 90, 72],
        name: '全国均值',
        areaStyle: { color: 'rgba(245,158,11,0.1)' },
        lineStyle: { color: '#f59e0b', width: 2, type: 'dashed' },
        itemStyle: { color: '#f59e0b' },
      }],
    }],
    legend: { bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
  }

  // 达标分布环形饼
  pieOption.value = {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['42%', '70%'], center: ['50%', '45%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: false },
      data: [
        { name: '达标', value: 70, itemStyle: { color: '#10b981' } },
        { name: '基本达标', value: 8, itemStyle: { color: '#f59e0b' } },
        { name: '不达标', value: 2, itemStyle: { color: '#ef4444' } },
      ],
    }],
  }
}

function onResize() { /* ChartCard 内部处理 */ }

onMounted(async () => {
  initChartOptions()
  try {
    await loadAll()
  } catch { /* 拦截器已提示 */ }
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  trendChart?.dispose()
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.guokao-page { padding: 0 0 24px; }

/* ===== Hero 大卡 ===== */
.hero-card {
  margin: 0 0 16px;
  padding: 28px 32px;
  background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 40%, #312e81 100%);
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  color: #fff;
  position: relative;
  overflow: hidden;
}
.hero-card::before {
  content: '';
  position: absolute;
  top: -30%; left: -10%;
  width: 200px; height: 200px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(91,110,245,0.3), transparent 70%);
  pointer-events: none;
}
.hero-card::after {
  content: '';
  position: absolute;
  bottom: -30%; right: -5%;
  width: 180px; height: 180px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(6,182,212,0.2), transparent 70%);
  pointer-events: none;
}
.hero-left { display: flex; align-items: center; gap: 20px; z-index: 1; }
.hero-badge { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.badge-ring {
  width: 80px; height: 80px;
  border-radius: 50%;
  background: conic-gradient(from 0deg, #5b6ef5, #10b981, #f59e0b, #ef4444, #5b6ef5);
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 0 24px rgba(91,110,245,0.4);
}
.badge-grade {
  font-size: 22px; font-weight: 800;
  background: linear-gradient(135deg, #fff, #c7d2fe);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.badge-desc { font-size: 13px; color: rgba(255,255,255,0.7); }
.hero-right {
  display: flex; gap: 20px; z-index: 1;
  flex-wrap: wrap;
}
.hero-stat { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 80px; }
.hero-stat-value { font-size: 26px; font-weight: 700; }
.hero-stat-label { font-size: 12px; color: rgba(255,255,255,0.6); }

/* ===== 渐变统计卡 ===== */
.stat-card {
  border-radius: 12px !important;
  overflow: hidden;
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
}
.stat-card:hover { transform: translateY(-4px); box-shadow: 0 12px 28px rgba(30,41,59,0.12) !important; }
.stat-card-inner { display: flex; align-items: center; gap: 12px; }
.stat-icon { width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; min-width: 0; }
.el-statistic { --el-statistic-content-font-size: 22px !important; }

/* ===== 维度表 ===== */
.card-title { font-size: 15px; font-weight: 600; color: #1e293b; }
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.dim-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.rank-row { display: flex; align-items: center; gap: 8px; padding: 8px 0; font-size: 13px; }
.rank-label { width: 80px; color: #64748b; }
.rank-bar-wrap { flex: 1; }
.rank-value { width: 60px; text-align: right; font-weight: 600; color: #1e293b; }

/* ===== 详情 Modal ===== */
.modal-header { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 600; }
.modal-stat { border-radius: 8px !important; text-align: center; padding: 12px 8px; }
.modal-stat-value { font-size: 22px; font-weight: 700; }
.modal-stat-label { font-size: 11px; color: #94a3b8; margin-top: 4px; }
.modal-chart-title { font-size: 14px; font-weight: 600; color: #1e293b; margin-bottom: 10px; }
.modal-chart { width: 100%; height: 200px; }

.pager { margin-top: 14px; display: flex; justify-content: flex-end; }
.text-muted { color: #909399; }
.unit { font-size: 12px; color: #909399; margin-left: 2px; }
</style>
