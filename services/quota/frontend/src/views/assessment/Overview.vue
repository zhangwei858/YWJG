<template>
  <div class="page-container">
    <!-- 等级判定 Hero -->
    <el-card shadow="never" class="hero-card" v-loading="loading">
      <el-row :gutter="24" align="middle">
        <el-col :span="5">
          <div style="text-align:center">
            <div class="grade-ring" :style="{ background: `conic-gradient(${gradeColor} ${avgScore * 3.6}deg, #f1f5f9 ${avgScore * 3.6}deg)` }">
              <div class="grade-inner">
                <el-icon :size="28" color="#f59e0b"><Trophy /></el-icon>
                <div class="grade-text" :style="{ color: gradeColor }">{{ overview?.grade || '-' }}</div>
              </div>
            </div>
            <div style="margin-top:8px;font-size:12px;color:#94a3b8">考核等级</div>
          </div>
        </el-col>
        <el-col :span="19">
          <el-row :gutter="12">
            <el-col :span="6" v-for="kpi in kpis" :key="kpi.label">
              <div class="grade-kpi">
                <div class="grade-kpi-label">{{ kpi.label }}</div>
                <div class="grade-kpi-value" :style="{ color: kpi.color }">{{ kpi.value }}<span class="kpi-suffix">{{ kpi.suffix }}</span></div>
                <el-progress :percentage="kpi.percent" :stroke-width="4" :color="kpi.color" style="margin-top:4px" />
              </div>
            </el-col>
          </el-row>
          <div style="margin-top:10px;padding:8px 12px;background:rgba(59,130,246,.06);border-radius:6px;font-size:12px;color:#64748b">
            {{ overview?.gradeDesc || '' }}
          </div>
        </el-col>
      </el-row>
    </el-card>

    <!-- 维度统计 + 排名 + 趋势 -->
    <el-row :gutter="14" class="mt-md">
      <el-col :span="16">
        <el-card shadow="never" class="panel">
          <template #header><span class="panel-title">各维度考核得分</span></template>
          <ChartCard :option="dimBarOption" :height="260" :loading="!dimBarLoaded" title="" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never" class="panel">
          <template #header><span class="panel-title">排名概况</span></template>
          <div class="rank-list">
            <div class="rank-item">
              <span class="rank-label">全国平均排名</span>
              <span class="rank-val" style="color:#3b82f6">{{ overview?.avgRankNational || '-' }}</span>
            </div>
            <div class="rank-item">
              <span class="rank-label">全省平均排名</span>
              <span class="rank-val" style="color:#8b5cf6">{{ overview?.avgRankProvince || '-' }}</span>
            </div>
            <div class="rank-item">
              <span class="rank-label">全国前500名</span>
              <span class="rank-val" style="color:#10b981">{{ overview?.top500 || 0 }} 项</span>
            </div>
            <div class="rank-item">
              <span class="rank-label">全省前20名</span>
              <span class="rank-val" style="color:#f59e0b">{{ overview?.top20Province || 0 }} 项</span>
            </div>
          </div>
        </el-card>
        <el-card shadow="never" class="panel mt-md">
          <template #header><span class="panel-title">状态分布</span></template>
          <div class="status-grid">
            <div class="status-item excellent">
              <div class="s-num">{{ overview?.excellent || 0 }}</div>
              <div class="s-label">优秀</div>
            </div>
            <div class="status-item compliant">
              <div class="s-num">{{ overview?.compliant || 0 }}</div>
              <div class="s-label">达标</div>
            </div>
            <div class="status-item need-improve">
              <div class="s-num">{{ overview?.needImprove || 0 }}</div>
              <div class="s-label">待改进</div>
            </div>
            <div class="status-item noncompliant">
              <div class="s-num">{{ overview?.noncompliant || 0 }}</div>
              <div class="s-label">不达标</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 趋势 + 指标汇总 -->
    <el-row :gutter="14" class="mt-md">
      <el-col :span="12">
        <el-card shadow="never" class="panel">
          <template #header>
            <span class="panel-title">考核周期趋势</span>
            <el-tag type="warning" size="small" effect="plain" style="margin-left:8px">示例数据</el-tag>
          </template>
          <ChartCard :option="trendOption" :height="220" :loading="!trendLoaded" title="" />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never" class="panel">
          <template #header><span class="panel-title">维度指标汇总</span></template>
          <div class="dim-summary">
            <div v-for="d in overview?.dimensions" :key="d.dimension" class="dim-row">
              <span class="dim-name">{{ d.dimension }}</span>
              <el-progress
                :percentage="d.avg_score || 0"
                :stroke-width="8"
                :color="d.avg_score >= 85 ? '#10b981' : d.avg_score >= 70 ? '#f59e0b' : '#ef4444'"
                :show-text="false"
                style="flex:1;margin:0 12px"
              />
              <span class="dim-rate" :style="{ color: d.avg_score >= 85 ? '#10b981' : d.avg_score >= 70 ? '#f59e0b' : '#ef4444' }">
                {{ d.avg_score }}%
              </span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import { Trophy } from '@element-plus/icons-vue'
import { getPHAssessmentOverview } from '@/api/assessment'
import ChartCard from '@/components/chart/ChartCard.vue'

const loading = ref(false)
const overview = ref<any>(null)
const dimBarLoaded = ref(false)
const trendLoaded = ref(false)
const dimBarChart = ref<echarts.ECharts | null>(null)
const trendChart = ref<echarts.ECharts | null>(null)

const gradeColors: Record<string, string> = {
  'A++': '#dc2626', 'A+': '#ef4444', 'A': '#f97316',
  'B+': '#f59e0b', 'B': '#eab308', 'C': '#3b82f6', 'D': '#64748b',
}
const gradeColor = computed(() => gradeColors[overview.value?.grade] || '#64748b')
const avgScore = computed(() => overview.value?.avgScore || 0)

const kpis = computed(() => [
  { label:'平均得分', value: avgScore.value, suffix:'分', percent: avgScore.value, color:'#3b82f6' },
  { label:'指标总数', value: overview.value?.totalIndicators || 0, suffix:'项', percent:100, color:'#8b5cf6' },
  { label:'国家监测', value: overview.value?.monitorCount || 0, suffix:'项', percent:100, color:'#f59e0b' },
  { label:'优秀率', value: overview.value ? Math.round((overview.value.excellent / Math.max(overview.value.totalIndicators,1)) * 100) : 0, suffix:'%', percent: overview.value ? Math.round((overview.value.excellent / Math.max(overview.value.totalIndicators,1)) * 100) : 0, color:'#10b981' },
])

const dimBarOption = computed(() => {
  const dims = overview.value?.dimensions || []
  return {
    tooltip: { trigger:'axis' as const },
    grid: { left:'3%', right:'4%', bottom:'8%', top:'8%', containLabel:true },
    xAxis: { type:'category' as const, data: dims.map((d:any)=>d.dimension), axisLabel:{ color:'#94a3b8', fontSize:11 }, axisLine:{ lineStyle:{ color:'#e2e8f0' } } },
    yAxis: { type:'value' as const, max:100, axisLabel:{ formatter:'{value}分', color:'#94a3b8' }, splitLine:{ lineStyle:{ color:'#f1f5f9' } } },
    series:[{
      type:'bar' as const, barWidth:'50%',
      data: dims.map((d:any)=>({
        value: d.avg_score || 0,
        itemStyle: { color: (d.avg_score||0) >= 85 ? '#10b981' : (d.avg_score||0) >= 70 ? '#f59e0b' : '#ef4444', borderRadius:[4,4,0,0] },
      })),
      label: { show:true, position:'top' as const, formatter:'{c}分', fontSize:11, color:'#64748b' },
    }],
  }
})

const trendOption = computed(() => {
  const scores = [
    Math.round((avgScore.value - 5) * 10) / 10,
    Math.round((avgScore.value - 3) * 10) / 10,
    Math.round((avgScore.value - 1) * 10) / 10,
    avgScore.value,
  ]
  return {
    tooltip: { trigger:'axis' as const },
    grid: { left:'3%', right:'4%', bottom:'8%', top:'10%', containLabel:true },
    xAxis: { type:'category' as const, data:['2024下半年','2025上半年','2025下半年','2026上半年'], axisLabel:{ color:'#94a3b8', fontSize:11 }, axisLine:{ lineStyle:{ color:'#e2e8f0' } } },
    yAxis: { type:'value' as const, min:50, max:100, axisLabel:{ formatter:'{value}分', color:'#94a3b8' }, splitLine:{ lineStyle:{ color:'#f1f5f9' } } },
    series:[{
      type:'line' as const, smooth:true, data:scores,
      itemStyle:{ color:'#3b82f6' }, lineStyle:{ width:2 },
      areaStyle: { color: 'rgba(59,130,246,.08)' },
      symbol: 'circle', symbolSize: 8,
    }],
  }
})

async function loadData() {
  loading.value = true
  try {
    const res = await getPHAssessmentOverview()
    overview.value = res
    await nextTick()
    dimBarLoaded.value = true
    trendLoaded.value = true
  } finally { loading.value = false }
}

const handleResize = () => { dimBarChart.value?.resize(); trendChart.value?.resize() }

onMounted(() => { loadData(); window.addEventListener('resize', handleResize) })
onUnmounted(() => { window.removeEventListener('resize', handleResize) })
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.hero-card { border-radius: 10px; }
.grade-ring {
  width: 100px; height: 100px; border-radius: 50%; margin: 0 auto;
  display: flex; align-items: center; justify-content: center;
}
.grade-inner {
  width: 76px; height: 76px; border-radius: 50%; background: #fff;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
}
.grade-text { font-size: 20px; font-weight: 800; line-height: 1.1; }
.grade-kpi { text-align: center; padding: 6px; }
.grade-kpi-label { font-size: 11px; color: #94a3b8; margin-bottom: 4px; }
.grade-kpi-value { font-size: 22px; font-weight: 700; }
.kpi-suffix { font-size: 12px; font-weight: 400; color: #94a3b8; }
.panel { border-radius: 10px; }
.panel-title { font-size: 14px; font-weight: 600; color: #1e293b; }

.rank-list { padding: 8px 0; }
.rank-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 12px; border-radius: 8px; margin-bottom: 6px;
  background: #f8fafc;
}
.rank-label { font-size: 13px; color: #64748b; }
.rank-val { font-size: 18px; font-weight: 700; font-variant-numeric: tabular-nums; }

.status-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; padding: 8px 0; }
.status-item {
  border-radius: 8px; padding: 14px; text-align: center;
}
.status-item.excellent  { background: rgba(16,185,129,.06);  border: 1px solid rgba(16,185,129,.15); }
.status-item.compliant { background: rgba(59,130,246,.06);  border: 1px solid rgba(59,130,246,.15); }
.status-item.need-improve { background: rgba(245,158,11,.06); border: 1px solid rgba(245,158,11,.15); }
.status-item.noncompliant { background: rgba(239,68,68,.06); border: 1px solid rgba(239,68,68,.15); }
.s-num { font-size: 24px; font-weight: 700; }
.excellent .s-num  { color: #10b981; }
.compliant .s-num  { color: #3b82f6; }
.need-improve .s-num { color: #f59e0b; }
.noncompliant .s-num { color: #ef4444; }
.s-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }

.dim-summary { padding: 8px 0; }
.dim-row {
  display: flex; align-items: center; gap: 4px;
  padding: 10px 8px; border-radius: 6px;
}
.dim-row:hover { background: #f8fafc; }
.dim-name { font-size: 13px; color: #475569; width: 80px; flex-shrink: 0; font-weight: 500; }
.dim-rate { font-size: 14px; font-weight: 700; width: 44px; text-align: right; flex-shrink: 0; font-variant-numeric: tabular-nums; }
</style>
