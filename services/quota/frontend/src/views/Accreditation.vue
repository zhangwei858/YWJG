<template>
  <div class="accreditation-page">
    <!-- 等级概览 Hero -->
    <el-card shadow="hover" class="hero-card" v-loading="loading">
      <el-row :gutter="24" align="middle">
        <el-col :span="6">
          <div style="text-align:center">
            <div class="grade-ring" :style="{ background: `conic-gradient(${gradeColor} ${overallRate * 3.6}deg, #f1f5f9 ${overallRate * 3.6}deg)` }">
              <div class="grade-inner">
                <el-icon :size="32" color="#f59e0b"><Trophy /></el-icon>
                <div class="grade-text" :style="{ color: gradeColor }">{{ overview?.grade || '-' }}</div>
              </div>
            </div>
            <div style="margin-top:8px;font-size:12px;color:#94a3b8">预判等级</div>
          </div>
        </el-col>
        <el-col :span="18">
          <el-row :gutter="16">
            <el-col :span="6" v-for="kpi in gradeKpis" :key="kpi.label">
              <div class="grade-kpi">
                <div class="grade-kpi-label">{{ kpi.label }}</div>
                <div class="grade-kpi-value" :style="{ color: kpi.color }">{{ kpi.value }}<span class="kpi-suffix">{{ kpi.suffix }}</span></div>
                <el-progress :percentage="kpi.percent" :stroke-width="4" :color="kpi.color" style="margin-top:4px" />
              </div>
            </el-col>
          </el-row>
          <div style="margin-top:12px;padding:8px 12px;background:rgba(91,110,245,0.08);border-radius:6px;font-size:12px;color:#64748b">
            评审标准：《三级医院评审标准（2025年版）》 — {{ overview?.grade_desc || '' }}
          </div>
        </el-col>
      </el-row>
    </el-card>

    <!-- 图表区 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">评审结果分布</span></template>
          <div ref="pieRef" class="chart-box"></div>
          <el-empty v-if="!pieLoaded && !loading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">各章节符合率</span></template>
          <div ref="barRef" class="chart-box"></div>
          <el-empty v-if="!barLoaded && !loading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never">
          <template #header><span class="card-title">专业类别符合率雷达</span></template>
          <div ref="radarRef" class="chart-box"></div>
          <el-empty v-if="!radarLoaded && !loading" description="暂无数据" :image-size="50" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 章节卡片 -->
    <el-row :gutter="12" class="mt-md">
      <el-col :span="12" v-for="ch in overview?.chapterStats" :key="ch.id">
        <el-card shadow="hover" class="chapter-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px">
            <div>
              <el-space>
                <span style="font-size:14px;font-weight:600;color:#1e293b">{{ ch.chapter_name }}</span>
                <el-tag v-if="ch.part === 1" size="small" type="danger" effect="dark">前置要求</el-tag>
                <el-tag v-else size="small" type="primary" effect="light">监测指标</el-tag>
              </el-space>
              <div style="font-size:11px;color:#94a3b8;margin-top:2px">
                共 {{ ch.total_indicators }} 项指标 · 关键 {{ ch.key_indicators }} 项
              </div>
            </div>
            <div style="text-align:right">
              <div :style="{ fontSize:24, fontWeight:800, color: chRateColor(ch.avg_rate) }">{{ chRate(ch.avg_rate) }}%</div>
              <div style="font-size:11px;color:#94a3b8">平均符合率</div>
            </div>
          </div>
          <div style="display:flex;gap:12px;font-size:12px;color:#64748b;margin-bottom:6px">
            <span><el-tag type="success" size="small">符合 {{ ch.compliant }}</el-tag></span>
            <span><el-tag type="warning" size="small">基本符合 {{ ch.partial }}</el-tag></span>
            <span><el-tag type="danger" size="small">不符合 {{ ch.noncompliant }}</el-tag></span>
          </div>
          <el-progress :percentage="ch.avg_rate || 0" :stroke-width="6" :color="chRateColor(ch.avg_rate)" :show-text="false" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 指标树 + 详情 -->
    <el-row :gutter="16" class="mt-md">
      <el-col :span="6">
        <el-card shadow="never" style="height:500px;overflow:auto">
          <template #header><span class="card-title">评审指标导航</span></template>
          <el-tree
            :data="treeData"
            :props="{ children: 'children', label: 'label' }"
            node-key="key"
            default-expand-all
            @node-click="handleNodeClick"
            style="font-size:13px"
          />
        </el-card>
      </el-col>
      <el-col :span="18">
        <el-card shadow="never" style="height:500px;overflow:auto">
          <template #header>
            <span class="card-title">{{ selectedSection?.section_name || '请选择左侧章节' }}</span>
          </template>
          <el-table v-if="selectedSection" :data="selectedSection.indicators" stripe border size="small" max-height="420">
            <el-table-column prop="indicator_code" label="编码" width="90">
              <template #default="{ row }"><el-tag size="small" effect="plain">{{ row.indicator_code }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="indicator_name" label="指标名称" min-width="180">
              <template #default="{ row }">
                <el-space>
                  <el-tag v-if="row.is_key" size="small" type="danger" effect="dark">关键</el-tag>
                  <span>{{ row.indicator_name }}</span>
                </el-space>
              </template>
            </el-table-column>
            <el-table-column prop="category" label="类别" width="90">
              <template #default="{ row }"><el-tag size="small">{{ row.category }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="target_value" label="目标值" width="80">
              <template #default="{ row }"><span style="font-size:12px">{{ row.target_value }}{{ row.unit }}</span></template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="statusType(row.status)" size="small">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="compliance_rate" label="符合率" width="100">
              <template #default="{ row }">
                <el-progress :percentage="row.compliance_rate || 0" :color="rateColor(row.compliance_rate)" :stroke-width="6" />
              </template>
            </el-table-column>
            <el-table-column prop="evaluator" label="评审员" width="80" />
            <el-table-column prop="issues" label="问题" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">
                <span :style="{ color: row.issues ? '#ef4444' : '#94a3b8', fontSize:12 }">{{ row.issues || (row.evidence ? row.evidence.substring(0,30)+'...' : '-') }}</span>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-else description="请选择左侧章节查看指标" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Trophy } from '@element-plus/icons-vue'
import { getAccreditationOverview, getAccreditationChapters, type AccreditationChapter } from '@/api/accreditation'

const loading = ref(false)
const overview = ref<any>(null)
const chapters = ref<AccreditationChapter[]>([])
const selectedSection = ref<any>(null)
const treeData = ref<any[]>([])

const pieRef = ref<HTMLElement>()
const barRef = ref<HTMLElement>()
const radarRef = ref<HTMLElement>()
const pieChart = ref<echarts.ECharts | null>(null)
const barChart = ref<echarts.ECharts | null>(null)
const radarChart = ref<echarts.ECharts | null>(null)
const pieLoaded = ref(false)
const barLoaded = ref(false)
const radarLoaded = ref(false)

const gradeColors: Record<string, string> = { '甲等': '#dc2626', '乙等': '#d97706', '丙等': '#059669' }
const gradeColor = computed(() => gradeColors[overview.value?.grade] || '#64748b')

const overallRate = computed(() => overview.value?.overallRate || 0)
const keyRate = computed(() => overview.value?.keyCompliantRate || 0)
const excellentRate = computed(() => overview.value?.excellentRate || 0)

const gradeKpis = computed(() => [
  { label: '总体符合度', value: overallRate.value, suffix: '%', percent: overallRate.value, color: '#3b82f6' },
  { label: '关键指标符合率', value: keyRate.value, suffix: '%', percent: keyRate.value, color: '#8b5cf6' },
  { label: '优秀率', value: excellentRate.value, suffix: '%', percent: excellentRate.value, color: '#10b981' },
  { label: '评审指标总数', value: overview.value?.totalIndicators || 0, suffix: '项', percent: 100, color: '#f59e0b' },
])

function chRateColor(rate: number): string {
  if (rate >= 90) return '#10b981'
  if (rate >= 80) return '#f59e0b'
  return '#ef4444'
}
function chRate(rate: number): string { return Math.round(rate * 10) / 10 + '' }
function statusType(s: string) {
  if (s === '符合') return 'success'
  if (s === '基本符合') return 'warning'
  if (s === '不符合') return 'danger'
  return 'info'
}
function rateColor(r: number) {
  if (r >= 90) return '#10b981'
  if (r >= 70) return '#f59e0b'
  return '#ef4444'
}

function buildTree(chapters: AccreditationChapter[]): any[] {
  return chapters.map(ch => ({
    key: `ch-${ch.id}`,
    label: `${ch.chapter_number} ${ch.chapter_name}`,
    children: ch.sections.map(sec => ({
      key: `sec-${sec.id}`,
      label: `${sec.section_name} (${sec.indicators.length}项)`,
      data: sec,
    })),
  }))
}

function handleNodeClick(data: any) {
  if (data.key?.startsWith('sec-')) {
    selectedSection.value = data.data
  }
}

async function loadOverview() {
  loading.value = true
  try {
    const [ovRes, chRes] = await Promise.all([getAccreditationOverview(), getAccreditationChapters()])
    overview.value = ovRes
    chapters.value = chRes
    treeData.value = buildTree(chRes)
    await nextTick()
    renderCharts()
    if (chRes.length > 0 && chRes[0].sections?.length > 0) {
      selectedSection.value = chRes[0].sections[0]
    }
  } finally {
    loading.value = false
  }
}

function renderCharts() {
  const ov = overview.value || {}
  // 饼图
  if (pieRef.value && ov.scoreStats?.length) {
    if (!pieChart.value) pieChart.value = echarts.init(pieRef.value)
    pieChart.value.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
      series: [{
        type: 'pie', radius: ['40%', '65%'], center: ['50%', '42%'],
        itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
        data: ov.scoreStats.map((s: any) => ({
          name: s.status, value: s.count,
          itemStyle: { color: s.status === '符合' ? '#10b981' : s.status === '基本符合' ? '#f59e0b' : s.status === '不符合' ? '#ef4444' : '#cbd5e1' },
        })),
      }],
    })
    pieLoaded.value = true
  }
  // 章节柱图
  if (barRef.value && ov.chapterStats?.length) {
    if (!barChart.value) barChart.value = echarts.init(barRef.value)
    barChart.value.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: ov.chapterStats.map((c: any) => c.chapter_name), axisLabel: { fontSize: 10, rotate: 15, color: '#64748b' } },
      yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%', color: '#64748b' } },
      series: [{
        type: 'bar', barWidth: '50%',
        data: ov.chapterStats.map((c: any) => ({
          value: Math.round((c.avg_rate || 0) * 10) / 10,
          itemStyle: { color: chRateColor(c.avg_rate), borderRadius: [4, 4, 0, 0] },
        })),
        label: { show: true, position: 'top', formatter: '{c}%', fontSize: 10 },
      }],
    })
    barLoaded.value = true
  }
  // 雷达图
  if (radarRef.value && ov.categoryStats?.length) {
    if (!radarChart.value) radarChart.value = echarts.init(radarRef.value)
    radarChart.value.setOption({
      tooltip: { trigger: 'item' },
      radar: {
        indicator: ov.categoryStats.slice(0, 8).map((c: any) => ({ name: c.category, max: 100 })),
        shape: 'polygon', splitNumber: 4,
        axisName: { color: '#64748b', fontSize: 11 },
        splitArea: { areaStyle: { color: ['rgba(91,110,245,0.02)','rgba(91,110,245,0.04)','rgba(91,110,245,0.06)','rgba(91,110,245,0.08)'] } },
        splitLine: { lineStyle: { color: '#e2e8f0' } }, axisLine: { lineStyle: { color: '#e2e8f0' } },
      },
      series: [{
        type: 'radar',
        data: [{
          value: ov.categoryStats.slice(0, 8).map((c: any) => Math.round((c.avg_rate || 0) * 10) / 10),
          name: '符合率',
          areaStyle: { color: 'rgba(91,110,245,0.15)' },
          lineStyle: { color: '#5b6ef5', width: 2 }, itemStyle: { color: '#5b6ef5' },
        }],
      }],
    })
    radarLoaded.value = true
  }
}

onMounted(() => loadOverview())
watch(() => overview.value?.totalIndicators, () => { nextTick(() => renderCharts()) })
const handleResize = () => { pieChart.value?.resize(); barChart.value?.resize(); radarChart.value?.resize() }
window.addEventListener('resize', handleResize)
onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  pieChart.value?.dispose(); pieChart.value = null
  barChart.value?.dispose(); barChart.value = null
  radarChart.value?.dispose(); radarChart.value = null
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.hero-card { border-radius: 12px; overflow: hidden; }
.grade-ring {
  width: 110px; height: 110px; border-radius: 50%; margin: 0 auto;
  display: flex; align-items: center; justify-content: center;
}
.grade-inner {
  width: 84px; height: 84px; border-radius: 50%; background: #fff;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
}
.grade-text { font-size: 22px; font-weight: 800; line-height: 1.2; }
.grade-kpi { text-align: center; padding: 8px; }
.grade-kpi-label { font-size: 11px; color: #94a3b8; margin-bottom: 4px; }
.grade-kpi-value { font-size: 22px; font-weight: 700; }
.kpi-suffix { font-size: 12px; font-weight: 400; }
.chart-box { width: 100%; height: 220px; }
.card-title { font-size: 14px; font-weight: 600; color: #1e293b; }
.chapter-card { border-radius: 10px; transition: transform 0.2s; }
.chapter-card:hover { transform: translateY(-2px); }
</style>
