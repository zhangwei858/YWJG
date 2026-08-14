<template>
  <div class="dashboard">
    <!-- 页面标题 -->
    <div class="page-header">
      <div class="page-title-wrap">
        <span class="page-title-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16">
            <rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/>
            <rect width="7" height="7" x="3" y="14" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/>
          </svg>
        </span>
        <h1 class="page-title">院领导驾驶舱</h1>
      </div>
      <div class="page-meta">
        <span class="clock">{{ currentTime }}</span>
        <span class="refresh-badge">自动刷新 60s</span>
      </div>
    </div>

    <!-- KPI 6卡片 -->
    <div class="kpi-row">
      <div v-for="card in statCards" :key="card.label" class="kpi-card" :class="card.accentClass">
        <div class="kpi-top">
          <div class="kpi-icon" :style="{ background: card.iconBg, color: card.iconColor }">
            <component :is="card.icon" :size="15" />
          </div>
          <span v-if="card.trend" class="kpi-trend" :class="card.trendDir">{{ card.trend }}</span>
        </div>
        <div class="kpi-value">{{ card.value }}<span class="kpi-unit">{{ card.suffix }}</span></div>
        <div class="kpi-label">{{ card.label }}</div>
        <div v-if="card.progress !== false" class="kpi-bar-wrap">
          <el-progress :percent="card.percent" :show-text="false" :stroke-width="3"
            :color="card.strokeColor" :track-color="'#f1f5f9'" style="border-radius:99px" />
        </div>
      </div>
    </div>

    <!-- 第一行：不良事件趋势 + 资质预警 + 科室排名 -->
    <div class="content-row">
      <!-- 不良事件趋势 -->
      <div class="chart-panel">
        <div class="panel-head">
          <span class="panel-head-line"></span>
          <span class="panel-head-title">不良事件趋势（近6月）</span>
        </div>
        <ChartCard :option="incidentChartOption" :height="260" :loading="!incidentLoaded" title="" />
      </div>

      <!-- 资质预警 -->
      <div class="alert-panel">
        <div class="panel-head">
          <span class="panel-head-line"></span>
          <span class="panel-head-title">资质到期预警</span>
          <el-badge :value="credentialAlerts.urgent + credentialAlerts.warning + credentialAlerts.notice" :max="99">
            <span class="total-badge">总计 {{ credentialAlerts.urgent + credentialAlerts.warning + credentialAlerts.notice }}</span>
          </el-badge>
        </div>
        <div class="alert-cards">
          <div class="alert-mini red">
            <div class="alert-mini-dot red"></div>
            <div class="alert-mini-num" style="color:#ef4444">{{ credentialAlerts.urgent }}</div>
            <div class="alert-mini-label">紧急</div>
          </div>
          <div class="alert-mini amber">
            <div class="alert-mini-dot amber"></div>
            <div class="alert-mini-num" style="color:#f59e0b">{{ credentialAlerts.warning }}</div>
            <div class="alert-mini-label">警告</div>
          </div>
          <div class="alert-mini blue">
            <div class="alert-mini-dot blue"></div>
            <div class="alert-mini-num" style="color:#3b82f6">{{ credentialAlerts.notice }}</div>
            <div class="alert-mini-label">提醒</div>
          </div>
        </div>
      </div>

      <!-- 科室质量排名 -->
      <div class="panel rank-panel">
        <div class="panel-head">
          <span class="panel-head-line" style="background:#10b981"></span>
          <span class="panel-head-title">科室质量排名</span>
        </div>
        <el-table :data="deptRanking" stripe size="small" style="font-size:13px; margin-top:4px">
          <el-table-column label="排名" width="50" align="center">
            <template #default="{ $index }">
              <el-tag :type="$index < 3 ? 'danger' : 'info'" size="small" round>{{ $index + 1 }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="dept_name" label="科室" min-width="100" />
          <el-table-column prop="pass_rate" label="合格率" width="80" align="right">
            <template #default="{ row }">
              <span :class="row.pass_rate >= 90 ? 'rate-ok' : 'rate-warn'">{{ row.pass_rate }}%</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <!-- 第二行：待办 + 质量指标趋势 -->
    <div class="content-row">
      <div class="panel">
        <div class="panel-head"><span class="panel-head-line"></span><span class="panel-head-title">待办事项</span></div>
        <div class="todo-list" v-loading="todoLoading" element-loading-background="rgba(248,250,252,0.6)">
          <div v-if="pendingTasks.length === 0" class="empty">暂无待办事项</div>
          <div v-for="task in pendingTasks" :key="task.id" class="todo-item">
            <el-tag :type="task.severity" size="small" effect="dark">{{ task.severityLabel }}</el-tag>
            <span class="todo-title">{{ task.title }}</span>
            <span class="todo-time">{{ task.time }}</span>
          </div>
        </div>
      </div>
      <div class="chart-panel">
        <div class="panel-head"><span class="panel-head-line"></span><span class="panel-head-title">质量指标趋势</span></div>
        <ChartCard :option="trendChartOption" :height="260" :loading="!trendLoaded && !loading" title="" />
      </div>
    </div>

    <!-- 第三行：核心制度趋势 + 最新预警 -->
    <div class="content-row two-col">
      <div class="chart-panel">
        <div class="panel-head"><span class="panel-head-line"></span><span class="panel-head-title">核心制度执行趋势（近6月）</span></div>
        <ChartCard :option="coreTrendChartOption" :height="260" :loading="!coreTrendLoaded" title="" />
      </div>
      <div class="panel feed-panel">
        <div class="panel-head">
          <span class="panel-head-line" style="background:#ef4444"></span>
          <span class="panel-head-title">最新预警</span>
          <span class="feed-toggle" @click="feedLayout = feedLayout === 'compact' ? 'spacious' : feedLayout === 'spacious' ? 'timeline' : 'compact'" tabindex="0" role="button" aria-label="切换预警布局">{{ feedLabel }}</span>
        </div>
        <div class="feed-list" :class="'feed-' + feedLayout">
          <div v-for="a in latestAlerts" :key="a.alert_id" class="feed-item" tabindex="0" :aria-label="`${a.title}，${a.dept_name}，${a.created_at}`">
            <span class="feed-tri" :style="{ borderLeftColor: a.severity === 'urgent' ? '#ef4444' : a.severity === 'warning' ? '#f59e0b' : '#3b82f6' }"></span>
            <div class="feed-body">
              <div class="feed-title">{{ a.title }}</div>
              <div class="feed-meta">{{ a.dept_name || '全院' }} · {{ a.created_at?.slice(0, 16) }}</div>
            </div>
          </div>
        </div>
        <el-empty v-if="latestAlerts.length === 0" description="暂无预警" :image-size="50" />
      </div>
    </div>

    <!-- 第四行：三个环形/柱状图 -->
    <div class="content-row three-charts">
      <div class="chart-panel">
        <div class="panel-head"><span class="panel-head-line" style="background:#10b981"></span><span class="panel-head-title">核心制度执行情况</span></div>
        <ChartCard :option="coreSystemPieOption" :height="240" title="" />
      </div>
      <div class="chart-panel">
        <div class="panel-head"><span class="panel-head-line" style="background:#3b82f6"></span><span class="panel-head-title">手术安全核查</span></div>
        <ChartCard :option="safetyCheckPieOption" :height="240" title="" />
      </div>
      <div class="chart-panel">
        <div class="panel-head"><span class="panel-head-line" style="background:#f59e0b"></span><span class="panel-head-title">病历等级分布</span></div>
        <ChartCard :option="recordGradeBarOption" :height="240" title="" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { getLeaderDashboard, getAlerts, type LeaderDashboard, type CredentialAlerts } from '@/api/dashboard'
import ChartCard from '@/components/chart/ChartCard.vue'
import { Warning, TrendCharts, DataAnalysis, DocumentChecked, FirstAidKit, Check } from '@element-plus/icons-vue'

// ===== KPI =====
const kpi = ref<Partial<LeaderDashboard['kpi']>>({ total_physicians: 0, credential_compliance_rate: 0, supervision_pass_rate: 0 })
const credentialAlerts = ref<CredentialAlerts>({ urgent: 0, warning: 0, notice: 0 })
const deptRanking = ref<any[]>([])
const coreTrendData = ref<any>({ months: [], series: [] })

const statCards = computed(() => [
  { label:'核心制度执行率', value: Math.round((kpi.value.credential_compliance_rate ?? 0) * 10) / 10, suffix:'%', icon:DocumentChecked,
    accentClass:'accent-blue', iconBg:'rgba(59,130,246,.08)', iconColor:'#3b82f6', trend:'+'+((kpi.value.credential_compliance_rate ?? 0) > 97 ? '0.5' : '0'), trendDir:'up' as const, progress:true, percent:Math.round(kpi.value.credential_compliance_rate ?? 0), strokeColor:'#3b82f6' },
  { label:'病历甲级率', value:94.5, suffix:'%', icon:Check,
    accentClass:'accent-green', iconBg:'rgba(16,185,129,.08)', iconColor:'#10b981', trend:'+1.2%', trendDir:'up' as const, progress:true, percent:94, strokeColor:'#10b981' },
  { label:'手术安全核查率', value:97.2, suffix:'%', icon:FirstAidKit,
    accentClass:'accent-amber', iconBg:'rgba(245,158,11,.08)', iconColor:'#f59e0b', trend:'+0.3%', trendDir:'up' as const, progress:true, percent:97, strokeColor:'#f59e0b' },
  { label:'指标达标率', value:88.6, suffix:'%', icon:TrendCharts,
    accentClass:'accent-purple', iconBg:'rgba(139,92,246,.08)', iconColor:'#8b5cf6', trend:'-0.8%', trendDir:'down' as const, progress:false },
  { label:'待处理预警', value: credentialAlerts.value.urgent + credentialAlerts.value.warning, suffix:'条', icon:Warning,
    accentClass:'accent-red', iconBg:'rgba(239,68,68,.08)', iconColor:'#ef4444', progress:false },
  { label:'不合理用药率', value:3.2, suffix:'%', icon:DataAnalysis,
    accentClass:'accent-cyan', iconBg:'rgba(6,182,212,.08)', iconColor:'#06b6d4', progress:true, percent:3, strokeColor:'#06b6d4' },
])

// ===== 待办 =====
const pendingTasks = ref([
  { id:1, severity:'danger' as const, severityLabel:'紧急',  title:'资质到期预警：3名医师即将到期', time:'10分钟前' },
  { id:2, severity:'warning' as const, severityLabel:'警告', title:'督导检查：心血管内科整改复核', time:'1小时前' },
  { id:3, severity:'info' as const,  severityLabel:'提醒', title:'不良事件：骨科报告需调查',      time:'2小时前' },
  { id:4, severity:'info' as const,  severityLabel:'提醒', title:'会诊申请：神经内科会诊待审批',  time:'3小时前' },
])

// ===== 最新预警 =====
const latestAlerts = ref<any[]>([])
const loading    = ref(false)
const todoLoading = ref(false)
const currentTime = ref('')
const incidentLoaded = ref(false)
const trendLoaded    = ref(false)
const coreTrendLoaded = ref(false)
const feedLayout = ref<'compact' | 'spacious' | 'timeline'>('compact')
const feedLabel = computed(() => ({ compact: '宽松模式', spacious: '卡片模式', timeline: '时间轴' }[feedLayout.value]))

// ===== 图表 =====
const incidentChartOption     = ref<any>(null)
const trendChartOption        = ref<any>(null)
const coreTrendChartOption    = ref<any>(null)
const coreSystemPieOption     = ref<any>(null)
const safetyCheckPieOption    = ref<any>(null)
const recordGradeBarOption    = ref<any>(null)

async function loadData() {
  loading.value = true; todoLoading.value = true
  try {
    const res: any = await getLeaderDashboard()
    if (!res) return
    kpi.value = res.kpi
    credentialAlerts.value = res.credential_alerts
    deptRanking.value = res.dept_ranking || []
    coreTrendData.value = res.core_system_trend
    renderIncidentChart(res.incident_trend || [])
    renderCoreTrendChart(res.core_system_trend)
  } catch {} finally { loading.value = false; todoLoading.value = false }
}

async function loadAlerts() {
  try {
    const res: any = await getAlerts({ limit: 8 })
    latestAlerts.value = (res.data || res) || []
  } catch {
    latestAlerts.value = [
      { alert_id:1, alert_type:'credential', title:'医师资质即将到期', detail:'3名医师资质30天内到期', severity:'urgent', dept_name:'心内科', created_at:'2026-08-12T10:00:00Z' },
      { alert_id:2, alert_type:'quality',    title:'病历质量预警',     detail:'昨日出院病历甲级率低于90%', severity:'warning', dept_name:'骨科', created_at:'2026-08-12T08:30:00Z' },
      { alert_id:3, alert_type:'drug',       title:'不合理用药提醒',   detail:'抗菌药物使用强度超标', severity:'notice',  dept_name:'呼吸科', created_at:'2026-08-11T16:00:00Z' },
    ]
  }
}

function renderIncidentChart(trend: Array<{ month:string; count:number; severe_count:number }>) {
  const months = trend.map((t: any) => t.month) || ['1月','2月','3月','4月','5月','6月']
  incidentChartOption.value = {
    tooltip: { trigger: 'axis' },
    legend: { data: ['总数','严重'], right: 12, top: 4, textStyle: { fontSize: 11, color: '#94a3b8' } },
    grid: { left: 12, right: 12, top: 36, bottom: 24, containLabel: true },
    xAxis: { type:'category', data: months, axisLabel:{ color:'#94a3b8', fontSize:11 }, axisLine:{ lineStyle:{ color:'#e2e8f0' } } },
    yAxis: { type:'value', splitLine:{ lineStyle:{ color:'#f1f5f9' } }, axisLabel:{ color:'#94a3b8', fontSize:11 } },
    series: [
      { name:'总数', type:'bar', data: trend.map((t:any)=>t.count), itemStyle:{ color:'#3b82f6', borderRadius:[4,4,0,0] }, barMaxWidth: 32 },
      { name:'严重', type:'bar', data: trend.map((t:any)=>t.severe_count), itemStyle:{ color:'#f59e0b', borderRadius:[4,4,0,0] }, barMaxWidth: 32 },
    ],
  }
  incidentLoaded.value = true
}

function renderCoreTrendChart(data: any) {
  const months = data?.months || ['1月','2月','3月','4月','5月','6月']
  const colors = ['#3b82f6','#10b981','#f59e0b','#ef4444','#8b5cf6','#06b6d4']
  const series = (data?.series || []).map((s:any, i:number) => ({
    name: s.check_type_name, type:'line', data: s.points.map((p:any)=>p.count),
    smooth:true, symbol:'circle', symbolSize:5, lineStyle:{ width:2 },
    itemStyle: { color: colors[i % colors.length] },
  }))
  coreTrendChartOption.value = {
    tooltip: { trigger:'axis' },
    legend: { data: data?.series?.map((s:any)=>s.check_type_name)||[], right:12, top:4, textStyle:{ fontSize:11, color:'#94a3b8' } },
    grid: { left:12, right:12, top:36, bottom:24, containLabel:true },
    xAxis: { type:'category', data:months, axisLabel:{ rotate:0, color:'#94a3b8', fontSize:11 }, axisLine:{ lineStyle:{ color:'#e2e8f0' } } },
    yAxis: { type:'value', splitLine:{ lineStyle:{ color:'#f1f5f9' } }, axisLabel:{ color:'#94a3b8', fontSize:11 } },
    series,
  }
  coreTrendLoaded.value = true
}

function renderTrendChart() {
  trendChartOption.value = {
    tooltip:{ trigger:'axis' },
    legend:{ data:['资质合规率','督导合格率'], right:12, top:4, textStyle:{ fontSize:11, color:'#94a3b8' } },
    grid:{ left:12, right:12, bottom:24, top:36, containLabel:true },
    xAxis:{ type:'category', data:['1月','2月','3月','4月','5月','6月'], axisLine:{ lineStyle:{ color:'#e2e8f0' } }, axisLabel:{ color:'#94a3b8', fontSize:11 } },
    yAxis:{ type:'value', splitLine:{ lineStyle:{ color:'#f1f5f9' } }, axisLabel:{ color:'#94a3b8' } },
    series:[
      { name:'资质合规率', type:'line', smooth:true, data:[96.2,96.8,97.1,97.5,97.3,97.8], itemStyle:{ color:'#3b82f6' }, lineStyle:{ width:2 }, areaStyle:{ color:'rgba(59,130,246,.06)' } },
      { name:'督导合格率', type:'line', smooth:true, data:[91.5,92.3,93.0,93.8,94.0,94.2], itemStyle:{ color:'#8b5cf6' }, lineStyle:{ width:2 }, areaStyle:{ color:'rgba(139,92,246,.06)' } },
    ],
  }
  trendLoaded.value = true
}

function initPieCharts() {
  const pieCommon = { tooltip:{ trigger:'item', formatter:'{b}: {c} ({d}%)' }, legend:{ bottom:4, textStyle:{ fontSize:11, color:'#94a3b8' } }, itemStyle:{ borderRadius:5, borderColor:'#fff', borderWidth:2 } }

  coreSystemPieOption.value = {
    ...pieCommon,
    series:[{ type:'pie', radius:['40%','66%'], center:['50%','48%'],
      label:{ show:false }, emphasis:{ label:{ show:true, fontSize:13, fontWeight:'bold' } },
      data:[
        { name:'执行中', value:78, itemStyle:{ color:'#10b981' } },
        { name:'待落实', value:15, itemStyle:{ color:'#f59e0b' } },
        { name:'不合规', value:7,  itemStyle:{ color:'#ef4444' } },
      ],
    }],
  }
  safetyCheckPieOption.value = {
    ...pieCommon,
    series:[{ type:'pie', radius:['40%','66%'], center:['50%','48%'],
      label:{ show:false },
      data:[
        { name:'已核查', value:94, itemStyle:{ color:'#10b981' } },
        { name:'未完成', value:6,  itemStyle:{ color:'#ef4444' } },
      ],
    }],
  }
  recordGradeBarOption.value = {
    tooltip:{ trigger:'axis', axisPointer:{ type:'shadow' } },
    grid:{ left:12, right:12, bottom:24, top:12, containLabel:true },
    xAxis:{ type:'category', data:['甲级','乙级','丙级'], axisLabel:{ color:'#94a3b8' } },
    yAxis:{ type:'value', splitLine:{ lineStyle:{ color:'#f1f5f9' } }, axisLabel:{ color:'#94a3b8' } },
    series:[{
      type:'bar', barWidth:'42%',
      data:[
        { value:856, itemStyle:{ color:{ type:'linear', x:0,y:0,x2:0,y2:1, colorStops:[{offset:0,color:'#34d399'},{offset:1,color:'#10b981'}] }, borderRadius:[4,4,0,0] }},
        { value:112, itemStyle:{ color:{ type:'linear', x:0,y:0,x2:0,y2:1, colorStops:[{offset:0,color:'#fbbf24'},{offset:1,color:'#f59e0b'}] }, borderRadius:[4,4,0,0] }},
        { value:18,  itemStyle:{ color:{ type:'linear', x:0,y:0,x2:0,y2:1, colorStops:[{offset:0,color:'#f87171'},{offset:1,color:'#ef4444'}] }, borderRadius:[4,4,0,0] }},
      ],
      label:{ show:true, position:'top', formatter:'{c}', fontSize:11, color:'#94a3b8' },
    }],
  }
}

function updateTime() {
  currentTime.value = new Date().toLocaleString('zh-CN', { year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit' })
}

let timer: ReturnType<typeof setInterval> | null = null
onMounted(async () => {
  await Promise.all([loadData(), loadAlerts()])
  renderTrendChart()
  initPieCharts()
  updateTime()
  timer = setInterval(() => { updateTime(); loadData() }, 60000)
})
onUnmounted(() => { if (timer !== null) { clearInterval(timer); timer = null } })
</script>

<style scoped>
.dashboard {
  min-height: 100%;
  padding: 0 0 24px;
  background: #f8fafc;
  animation: fadeInUp .4s cubic-bezier(.16,1,.3,1);
}

/* ===== 页面标题 ===== */
.page-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 20px 0 16px;
}
.page-title-wrap { display: flex; align-items: center; gap: 8px; }
.page-title-icon { color: #3b82f6; }
.page-title { font-size: 18px; font-weight: 700; color: #0f172a; margin: 0; }
.page-meta  { display: flex; align-items: center; gap: 12px; }
.clock      { font-size: 13px; color: #94a3b8; font-variant-numeric: tabular-nums; }
.refresh-badge {
  font-size: 11px; padding: 2px 10px; border-radius: 99px;
  border: 1px solid #e2e8f0; color: #94a3b8;
}

/* ===== KPI 6卡片 ===== */
.kpi-row {
  display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 20px;
}
.kpi-card {
  background: #fff; border-radius: 10px; padding: 16px 16px 12px;
  border: 1px solid #e8ecf1; transition: all .2s cubic-bezier(.16,1,.3,1);
}
.kpi-card:hover { box-shadow: 0 4px 12px rgba(15,23,42,.07); transform: translateY(-1px); border-color: transparent; }
.kpi-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.kpi-icon { width: 28px; height: 28px; border-radius: 7px; display: flex; align-items: center; justify-content: center; }
.kpi-trend { font-size: 11px; font-weight: 600; padding: 2px 7px; border-radius: 10px; }
.kpi-trend.up  { color: #10b981; background: rgba(16,185,129,.08); }
.kpi-trend.down{ color: #ef4444; background: rgba(239,68,68,.08); }
.kpi-value { font-size: 26px; font-weight: 700; color: #0f172a; line-height: 1.1; font-variant-numeric: tabular-nums; }
.kpi-unit   { font-size: 14px; font-weight: 400; color: #94a3b8; margin-left: 1px; }
.kpi-label  { font-size: 12px; color: #94a3b8; margin-top: 4px; font-weight: 500; }
.kpi-bar-wrap { margin-top: 10px; }

.accent-blue  .kpi-icon { background: rgba(59,130,246,.08);  color: #3b82f6; }
.accent-green .kpi-icon { background: rgba(16,185,129,.08); color: #10b981; }
.accent-amber .kpi-icon { background: rgba(245,158,11,.08); color: #f59e0b; }
.accent-purple .kpi-icon{ background: rgba(139,92,246,.08); color: #8b5cf6; }
.accent-red   .kpi-icon { background: rgba(239,68,68,.08);  color: #ef4444; }
.accent-cyan  .kpi-icon { background: rgba(6,182,212,.08);  color: #06b6d4; }

/* ===== 内容行通用 ===== */
.content-row { display: grid; gap: 16px; margin-bottom: 20px; }

.panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden;
}
.chart-panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden;
}
.alert-panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden;
}

.panel-head {
  display: flex; align-items: center; gap: 8px;
  padding: 13px 18px 11px; border-bottom: 1px solid #f1f5f9;
}
.panel-head-line { width: 3px; height: 13px; background: #3b82f6; border-radius: 2px; flex-shrink: 0; }
.panel-head-title { font-size: 14px; font-weight: 600; color: #0f172a; }
.total-badge { font-size: 11px; color: #ef4444; background: rgba(239,68,68,.06); padding: 1px 7px; border-radius: 99px; margin-left: auto; }

/* 资质预警彩色块 */
.alert-cards { display: flex; gap: 8px; padding: 14px 16px; }
.alert-mini {
  flex: 1; padding: 12px 8px; border-radius: 8px; text-align: center; border: 1px solid transparent;
}
.alert-mini.red   { background: rgba(239,68,68,.04);  border-color: rgba(239,68,68,.12); }
.alert-mini.amber { background: rgba(245,158,11,.04); border-color: rgba(245,158,11,.12); }
.alert-mini.blue  { background: rgba(59,130,246,.04); border-color: rgba(59,130,246,.12); }
.alert-mini-dot { width: 7px; height: 7px; border-radius: 50%; margin: 0 auto 6px; }
.alert-mini-dot.red   { background: #ef4444; }
.alert-mini-dot.amber { background: #f59e0b; }
.alert-mini-dot.blue  { background: #3b82f6; }
.alert-mini-num { font-size: 24px; font-weight: 700; line-height: 1; }
.alert-mini-label { font-size: 12px; color: #94a3b8; margin-top: 4px; font-weight: 500; }

/* 待办 */
.todo-list { max-height: 200px; overflow-y: auto; padding: 4px 0; }
.empty { text-align: center; color: #94a3b8; padding: 24px; font-size: 13px; }
.todo-item {
  display: flex; align-items: center; gap: 8px;
  padding: 9px 16px; border-bottom: 1px solid #f1f5f9; font-size: 13px;
}
.todo-item:last-child { border-bottom: none; }
.todo-title { flex: 1; color: #475569; }
.todo-time  { color: #94a3b8; font-size: 11px; white-space: nowrap; }

.rate-ok   { color: #10b981; font-weight: 600; }
.rate-warn { color: #ef4444; font-weight: 600; }

/* 预警流 */
.feed-toggle {
  font-size: 11px; color: #3b82f6; cursor: pointer; padding: 1px 6px; border-radius: 3px; transition: background .15s;
}
.feed-toggle:hover { background: rgba(59,130,246,.06); }
.feed-toggle:focus-visible { outline: 2px solid #3b82f6; outline-offset: 1px; }

.feed-list { padding: 8px 0; max-height: 260px; overflow-y: auto; }
.feed-item {
  display: flex; gap: 8px; padding: 10px 16px;
  cursor: pointer; transition: background .15s;
}
.feed-item:hover { background: #f8fafc; }
.feed-item:focus-visible { outline: 2px solid #3b82f6; outline-offset: -2px; margin: 2px; border-radius: 6px; }

.feed-compact .feed-tri {
  width: 0; height: 0;
  border-top: 4px solid transparent; border-bottom: 4px solid transparent;
  border-left: 5px solid; flex-shrink: 0; margin-top: 4px;
}
.feed-compact .feed-body { flex: 1; min-width: 0; }
.feed-compact .feed-title { font-size: 13px; color: #334155; font-weight: 500; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.feed-compact .feed-meta  { font-size: 11px; color: #94a3b8; margin-top: 2px; }

.feed-spacious .feed-list { max-height: none; overflow: visible; }
.feed-spacious .feed-item { padding: 12px 16px; border-radius: 8px; border: 1px solid #f1f5f9; margin: 0 8px 6px; }
.feed-spacious .feed-item:hover { border-color: #3b82f6; background: rgba(59,130,246,.02); }
.feed-spacious .feed-tri { display: none; }
.feed-spacious .feed-title { font-size: 13px; line-height: 1.5; }
.feed-spacious .feed-meta  { font-size: 11px; color: #94a3b8; margin-top: 4px; }

.feed-timeline .feed-item { align-items: flex-start; padding: 10px 16px; }
.feed-timeline .feed-tri { margin-top: 5px; }
.feed-timeline .feed-title { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.feed-timeline .feed-meta { display: none; }

/* ===== 布局变体 ===== */
.content-row.two-col { grid-template-columns: 1fr 340px; }
.content-row.three-charts { grid-template-columns: repeat(3, 1fr); }

/* 响应式 */
@media (max-width: 1200px) {
  .kpi-row { grid-template-columns: repeat(3, 1fr); }
  .content-row.two-col { grid-template-columns: 1fr; }
  .content-row.three-charts { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 768px) {
  .kpi-row { grid-template-columns: repeat(2, 1fr); }
  .content-row.three-charts { grid-template-columns: 1fr; }
}
</style>
