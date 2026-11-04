<template>
  <div class="portal">
    <!-- ===== 顶部导航栏 ===== -->
    <header class="topbar" role="banner">
      <div class="topbar-left">
        <!-- Logo -->
        <div class="brand-logo">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="20" height="20" aria-hidden="true">
            <rect x="3" y="3" width="7" height="7" rx="1"/>
            <rect x="14" y="3" width="7" height="7" rx="1"/>
            <rect x="3" y="14" width="7" height="7" rx="1"/>
            <rect x="14" y="14" width="7" height="7" rx="1"/>
          </svg>
          <span class="brand-text">医院医务监管系统</span>
        </div>
        <div class="topbar-sep"></div>
        <div class="topbar-tab">服务门户</div>
      </div>
      <div class="topbar-right">
        <span class="clock">{{ currentTime }}</span>
        <div class="user-pill">
          <div class="avatar">{{ user?.real_name?.[0] || 'U' }}</div>
          <span class="uname">{{ user?.real_name || '系统管理员' }}</span>
        </div>
        <el-button text class="exit-btn" @click="handleLogout">退出</el-button>
      </div>
    </header>

    <main class="main" role="main">
      <!-- ===== 驾驶舱标题栏 ===== -->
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
        <span class="page-subtitle">核心指标实时监控 · 数据每日更新</span>
      </div>

      <!-- ===== KPI 6卡片行 ===== -->
      <div class="kpi-row">
        <div v-for="k in kpis" :key="k.label" class="kpi-card" :class="k.accentClass">
          <div class="kpi-top">
            <div class="kpi-icon" :style="{ background: k.iconBg, color: k.iconColor }">
              <component :is="k.icon" :size="15" />
            </div>
          </div>
          <div class="kpi-value">
            <template v-if="k.value !== null">
              {{ kpiDisplay(k) }}<span class="kpi-unit">{{ k.unit }}</span>
            </template>
            <template v-else>—<span class="kpi-unit">数据建设中</span></template>
          </div>
          <div class="kpi-label">{{ k.label }}</div>
        </div>
      </div>

      <!-- ===== 图表 + 预警区 ===== -->
      <div class="content-row">
        <!-- 左侧：不良事件趋势图 -->
        <div class="chart-panel">
          <div class="panel-head">
            <span class="panel-head-line"></span>
            <span class="panel-head-title">不良事件趋势（近6月）</span>
          </div>
          <div class="chart-wrap" v-loading="!incidentLoaded" element-loading-background="rgba(248,250,252,0.8)">
            <div ref="incidentChartRef" class="echart" style="height:280px"></div>
          </div>
        </div>

        <!-- 右侧：资质预警 + 最新预警 -->
        <div class="right-col">
          <!-- 资质到期预警 -->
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

          <!-- 最新预警 -->
          <div class="feed-panel">
            <div class="panel-head">
              <span class="panel-head-line"></span>
              <span class="panel-head-title">最新预警</span>
              <span class="feed-toggle" @click="feedLayout = feedLayout === 'compact' ? 'spacious' : feedLayout === 'spacious' ? 'timeline' : 'compact'" tabindex="0" role="button" aria-label="切换预警布局">{{ feedLabel }}</span>
            </div>
            <div class="feed-list" :class="'feed-' + feedLayout">
              <div v-for="a in alerts" :key="a.id" class="feed-item" tabindex="0" :aria-label="`${a.title}，${a.dept}，${a.time}`">
                <span class="feed-tri" :style="{ borderLeftColor: a.dot }"></span>
                <div class="feed-body">
                  <div class="feed-title">{{ a.title }}</div>
                  <div class="feed-meta">{{ a.dept }} · {{ a.time }}</div>
                </div>
              </div>
              <el-empty v-if="alertsLoaded && alerts.length === 0" description="暂无预警" :image-size="60" />
            </div>
          </div>
        </div>
      </div>

      <!-- ===== 应用服务 ===== -->
      <section class="svc-section" aria-label="应用服务">
        <div class="svc-head">
          <div class="svc-label">
            <span class="svc-bar"></span>
            <span class="svc-title">应用服务</span>
          </div>
          <span class="svc-hint">快速进入功能模块</span>
        </div>
        <div class="svc-grid">
          <div
            v-for="s in services" :key="s.key"
            class="svc-card"
            @click="openService(s)"
            tabindex="0"
            role="link"
            :aria-label="`${s.title}：${s.description}`"
            @keydown.enter="openService(s)"
          >
            <div class="svc-card-head">
              <div class="svc-ico" :style="{ background: s.grad }">
                <component :is="s.icon" :size="16" />
              </div>
              <div class="svc-card-info">
                <div class="svc-name">{{ s.title }}</div>
                <div class="svc-desc">{{ s.description }}</div>
              </div>
            </div>
            <div class="svc-actions">
              <button v-for="action in s.actions" :key="action" class="svc-action-btn">{{ action }}</button>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getLeaderDashboard, getAlerts } from '@/api/dashboard'
import {
  broadcastLogoutToChildren,
  SSO_ALLOWED_ORIGINS,
  SSO_REFRESH_FAILED,
  SSO_REFRESH_REQUEST,
} from '@ywjg/shared/sso'
import { refreshSession } from '@ywjg/shared/request'
import {
  DocumentChecked, Check, TrendCharts, Warning, DataAnalysis, Reading,
  Management, Tickets, Odometer, Connection,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const user = ref(auth.user)
const currentTime = ref('')
const feedLayout = ref<'compact' | 'spacious' | 'timeline'>('compact')
const feedLabel = computed(() => ({ compact: '宽松模式', spacious: '卡片模式', timeline: '时间轴' }[feedLayout.value]))
const incidentLoaded = ref(false)
const incidentMonths = ref<string[]>([])
const incidentCounts = ref<number[]>([])
const incidentSevere = ref<number[]>([])
const incidentChartRef = ref<HTMLElement>()
let incidentChart: echarts.ECharts | null = null

const TICK_OPTS: Intl.DateTimeFormatOptions = {
  year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hour12: false,
}
function tick() { currentTime.value = new Date().toLocaleString('zh-CN', TICK_OPTS) }

// ===== KPI 数据 =====
const kpiValue = ref({
  credential_compliance_rate: 0,
  supervision_pass_rate: 0,
  record_grade_a_rate: 0,
  surgery_check_rate: 0,
  metric_pass_rate: 0,
  unreasonable_drug_rate: 0,
})
const credentialAlerts = ref({ urgent: 0, warning: 0, notice: 0 })

const kpis = computed(() => [
  { label:'资质合规率', value: kpiValue.value.credential_compliance_rate ?? null, fmt: 1, unit:'%', icon:DocumentChecked,
    accentClass:'accent-blue', iconBg:'rgba(59,130,246,.08)', iconColor:'#3b82f6' },
  { label:'病历甲级率', value: kpiValue.value.record_grade_a_rate ?? null, unit:'%', icon:Check,
    accentClass:'accent-green', iconBg:'rgba(16,185,129,.08)', iconColor:'#10b981' },
  { label:'手术安全核查率', value: kpiValue.value.surgery_check_rate ?? null, unit:'%', icon:Check,
    accentClass:'accent-amber', iconBg:'rgba(245,158,11,.08)', iconColor:'#f59e0b' },
  { label:'指标达标率', value: kpiValue.value.metric_pass_rate ?? null, unit:'%', icon:TrendCharts,
    accentClass:'accent-purple', iconBg:'rgba(139,92,246,.08)', iconColor:'#8b5cf6' },
  { label:'待处理预警', value: credentialAlerts.value.urgent + credentialAlerts.value.warning, unit:'条', icon:Warning,
    accentClass:'accent-red', iconBg:'rgba(239,68,68,.08)', iconColor:'#ef4444' },
  { label:'不合理用药率', value: kpiValue.value.unreasonable_drug_rate ?? null, unit:'%', icon:DataAnalysis,
    accentClass:'accent-cyan', iconBg:'rgba(6,182,212,.08)', iconColor:'#06b6d4' },
])

// CM-007: 接口无对应口径的 KPI 显示"—"占位，禁止编造数值
function kpiDisplay(k: { value: number | null; fmt?: number }): string {
  if (k.value === null || k.value === undefined || Number.isNaN(k.value)) return '—'
  return k.fmt ? k.value.toFixed(1) : String(k.value)
}

// ===== 图表 =====
const incidentOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { data: ['总数','严重'], right: 12, top: 0, textStyle: { fontSize: 11, color: '#94a3b8' } },
  grid: { left: 12, right: 12, top: 36, bottom: 24, containLabel: true },
  xAxis: { type:'category', data: incidentMonths.value, axisLabel:{ color:'#94a3b8', fontSize:11 }, axisLine:{ lineStyle:{ color:'#e2e8f0' } } },
  yAxis: { type:'value', splitLine:{ lineStyle:{ color:'#f1f5f9' } }, axisLabel:{ color:'#94a3b8', fontSize:11 } },
  series: [
    { name:'总数', type:'bar', data: incidentCounts.value, itemStyle:{ color:'#3b82f6', borderRadius:[4,4,0,0] }, barMaxWidth: 32 },
    { name:'严重', type:'bar', data: incidentSevere.value,  itemStyle:{ color:'#f59e0b', borderRadius:[4,4,0,0] }, barMaxWidth: 32 },
  ],
}))

// ===== 预警流（CM-007：接口失败保留空态，不再使用 mock 数组）=====
const alerts = ref<Array<{ id: number; dot: string; title: string; dept: string; time: string }>>([])
const alertsLoaded = ref(false)

function alertDot(a: { severity?: string; alert_type?: string }): string {
  return a.severity === 'urgent' || a.severity === 'expired' ? '#ef4444'
    : a.severity === 'warning' ? '#f59e0b' : '#3b82f6'
}

// 子系统入口地址：开发默认 localhost，部署时通过 Vite 环境变量覆盖（.env.production）
const APP_URLS: Record<string, string> = {
  'bern-drg':        import.meta.env.VITE_APP_URL_BERN_DRG || 'http://localhost:3006',
  'medical-quality': import.meta.env.VITE_APP_URL_MEDICAL_QUALITY || 'http://localhost:3004/medical-quality',
  'medical-admin':   import.meta.env.VITE_APP_URL_MEDICAL_ADMIN || 'http://localhost:3004/medical-admin',
  'quota-analytics': import.meta.env.VITE_APP_URL_QUOTA_ANALYTICS || 'http://localhost:3003/analytics',
  'quota-qc':        import.meta.env.VITE_APP_URL_QUOTA_QC || 'http://localhost:3003/qc',
  'uaca-pre':        import.meta.env.VITE_APP_URL_UACA || 'http://localhost:3002',
  'data-front':      import.meta.env.VITE_APP_URL_DATAFRONT || 'http://localhost:3007',
}

// ===== 服务 =====
interface Svc { key:string; title:string; description:string; icon:any; grad:string; url:string; actions:string[] }
const services: Svc[] = [
  { key:'bern-drg',      title:'DRG综合运行分析', description:'分组查询、病组分析与病案报表',     icon:DataAnalysis,  grad:'linear-gradient(135deg,#3b82f6,#60a5fa)', url:APP_URLS['bern-drg'], actions:['质量看板','入组统计','病组分析','入组推理','病案报表'] },
  { key:'medical-quality', title:'医疗质控与安全预警', description:'医疗事件监控、合规监管与风险防范', icon:Warning, grad:'linear-gradient(135deg,#ef4444,#f87171)', url:APP_URLS['medical-quality'], actions:['三级查房','合理用药','不良事件','预警记录'] },
  { key:'medical-admin',   title:'医务综合与人员管理', description:'人员档案、资质考核与日常院务办公', icon:Management, grad:'linear-gradient(135deg,#0ea5e9,#38bdf8)', url:APP_URLS['medical-admin'], actions:['医师档案','资质授权','医师考核','培训课程','排班管理'] },
  { key:'quota-analytics', title:'宏观决策与绩效评审', description:'运营决策分析、医疗服务分析与绩效评审', icon:TrendCharts, grad:'linear-gradient(135deg,#6366f1,#818cf8)', url:APP_URLS['quota-analytics'], actions:['监测总览','医疗服务分析','HQMS单病种','国考指标','评审概览'] },
  { key:'quota-qc',       title:'医疗质控与指标运维', description:'病案审查、缺陷分析与指标体系配置', icon:Reading,    grad:'linear-gradient(135deg,#10b981,#34d399)', url:APP_URLS['quota-qc'], actions:['病案首页质控','病历内涵质控','指标配置','指标看板'] },
  { key:'uaca-pre',      title:'用户中心',       description:'权限与组织架构管理',           icon:Odometer,      grad:'linear-gradient(135deg,#f59e0b,#fbbf24)', url:APP_URLS['uaca-pre'], actions:['角色权限','组织架构','操作日志','接口配置'] },
  { key:'data-front',    title:'数据集成和公共计算', description:'数据接入、视图映射与跑批调度',   icon:Connection,    grad:'linear-gradient(135deg,#14b8a6,#2dd4bf)', url:APP_URLS['data-front'], actions:['源库连接','视图映射','跑批调度','运行监控'] },
]

// 已打开的服务窗口引用（用于复用）。
// 必须是普通 Map，不能放进 ref/reactive：子窗口与门户跨源（:3001 ↔ :3002），
// Vue 的响应式读写会对值做 __v_isRef / __v_raw 探测，读跨源 Window 的任意属性都会
// 抛 SecurityError（"Blocked a frame with origin ... from accessing a cross-origin frame"），
// 表现就是复用窗口/登出广播整条链路在真实浏览器里静默炸掉
const serviceWindows = new Map<string, Window>()

// T-1（SHR-011 发送侧）：每个子窗口一条 500ms 重发定时器，
// 必须可按 key 停掉——登出与组件卸载都要停，否则已失效凭据会被持续重注
const serviceTimers = new Map<string, ReturnType<typeof setInterval>>()

function stopAuthTimer(key: string) {
  const t = serviceTimers.get(key)
  if (t !== undefined) { clearInterval(t); serviceTimers.delete(key) }
}

function stopAllAuthTimers() {
  for (const key of [...serviceTimers.keys()]) stopAuthTimer(key)
}

/** 子服务 origin（与 openService 使用同一份 APP_URLS） */
function serviceOrigin(key: string): string | null {
  const s = services.find((x) => x.key === key)
  if (!s) return null
  try {
    return new URL(s.url, window.location.origin).origin
  } catch {
    return null
  }
}

/** 把门户当前 token 推给某个子窗口（重发循环与刷新后即时广播共用） */
function sendAuthTo(key: string, win: Window) {
  const origin = serviceOrigin(key)
  const at = localStorage.getItem('access_token')
  if (!origin || !at) return
  try {
    win.postMessage(
      {
        type: 'SSO_AUTH',
        token: at,
        refresh_token: localStorage.getItem('refresh_token') || '',
        username: auth.user?.username || '',
        real_name: auth.user?.real_name || '',
      },
      origin,
    )
  } catch {}
}

function broadcastAuth() {
  for (const [key, win] of serviceWindows) {
    if (!win.closed) sendAuthTo(key, win)
  }
}

// 子应用刷新请求合并成一次：与门户自身 401 的刷新共用 request 层的单飞锁
let portalRefreshInflight: Promise<void> | null = null

function handleChildRefresh(failedToken: string) {
  if (portalRefreshInflight) return
  portalRefreshInflight = refreshSession('/api/v1/cooperation', failedToken)
    .then((outcome) => {
      if (outcome.kind === 'ok') {
        // 门户 localStorage 已由 request 层写入轮换后的新 token，立即广播，
        // 不等 500ms 定时器——子应用正在等新值重放原请求
        broadcastAuth()
      } else if (outcome.kind === 'fatal') {
        for (const win of serviceWindows.values()) {
          try {
            win.postMessage({ type: SSO_REFRESH_FAILED }, '*')
          } catch {}
        }
      }
      // transient（网络/5xx/限流）：不广播失败，子应用超时后自行兜底重试
    })
    .finally(() => {
      portalRefreshInflight = null
    })
}

/**
 * 子应用请求门户统一刷新。
 * 只接受白名单 origin，且发送方必须是本页 window.open 出来的子窗口——
 * 防止任意页面借 opener 关系驱动门户轮换 refresh_token。
 */
function handleServiceMessage(event: MessageEvent) {
  if (!SSO_ALLOWED_ORIGINS.has(event.origin)) return
  if (![...serviceWindows.values()].some((w) => w === event.source)) return
  const data = event.data
  if (data && data.type === SSO_REFRESH_REQUEST) {
    handleChildRefresh(String(data.failedToken || ''))
  }
}

function openService(s: Svc) {
  if (!localStorage.getItem('access_token')) { ElMessage.warning('请先登录'); router.push('/login'); return }

  // 支持相对地址（生产统一网关子路径，如 /admin/）与绝对地址（开发 localhost:300X）
  const u = new URL(s.url, window.location.origin)
  // 通过 postMessage 安全传递 token（不经过 URL）：
  // 每次发送只读 localStorage 的当前值——门户静默刷新（token 轮换）后，
  // 子窗口才能收到新 token，避免轮换分歧导致子窗口会话被吊销。
  // 读不到即为已登出：此时停止重发，绝不回退到打开窗口时捕获的旧值
  const sendAuth = (win: Window) => {
    if (!localStorage.getItem('access_token')) { stopAuthTimer(s.key); return }
    sendAuthTo(s.key, win)
  }

  const startResendLoop = (win: Window) => {
    stopAuthTimer(s.key)
    sendAuth(win)
    serviceTimers.set(s.key, setInterval(() => {
      if (win.closed) { stopAuthTimer(s.key); serviceWindows.delete(s.key); return }
      sendAuth(win)
    }, 500))
  }

  // 复用已有窗口：相同 key 不重复打开（重发循环可能已在登出时停掉，需重启补发登录态）
  const reused = serviceWindows.get(s.key)
  if (reused && !reused.closed) {
    reused.focus()
    startResendLoop(reused)
    return
  }

  const win = window.open(u.toString(), s.key)
  if (!win) { ElMessage.error('请允许弹窗'); return }

  serviceWindows.set(s.key, win)
  startResendLoop(win)
}

function handleLogout() {
  // T-1（SHR-011 发送侧）：先停发、再向子窗口广播登出——接收端（shared/sso initSSOLogin）
  // 收到 SSO_LOGOUT 后清理本地凭据并把该 token 记入否决名单，门户此后无从重放
  stopAllAuthTimers()
  broadcastLogoutToChildren([...serviceWindows.values()])
  serviceWindows.clear()
  // 顺序要紧：logout() 同步取走两枚令牌、并把 Authorization 直接写进登出请求，
  // 因此可以先发吊销、再立刻清本地——后端往返不再与本地清理抢时序。
  // 本地清理必须在 push('/login') 之前落地：门户守卫对"已登录访问 /login"会反向弹回 '/'，
  // 而 reset() 原本在 await 之后才执行，登出按钮因此"看起来没反应"
  const revoke = auth.logout()
  auth.reset()
  router.push('/login')
  // 后端往返失败不影响前端登出：旧 access token 仍由自然过期兜底
  revoke.catch(() => {})
}

// 初始化 ECharts
function initIncidentChart() {
  if (!incidentChartRef.value) return
  incidentChart = echarts.init(incidentChartRef.value)
  incidentChart.setOption(incidentOption.value)
  incidentLoaded.value = true
}

const handleResize = () => incidentChart?.resize()

let timer: ReturnType<typeof setInterval> | null = null
// 加载驾驶舱真实数据
async function loadDashboard() {
  try {
    const [dashRes, alertRes] = await Promise.all([
      getLeaderDashboard(),
      getAlerts({ limit: 20 }),
    ])
    // 拦截器已解包 response.data.data，这里拿到的直接是业务数据
    const d = dashRes || {}
    kpiValue.value = d.kpi || {
      credential_compliance_rate: 0,
      supervision_pass_rate: 0,
      record_grade_a_rate: 0,
      surgery_check_rate: 0,
      metric_pass_rate: 0,
      unreasonable_drug_rate: 0,
    }
    credentialAlerts.value = d.credential_alerts || { urgent: 0, warning: 0, notice: 0 }
    
    // 不良事件趋势图
    const trend = d.incident_trend || []
    incidentMonths.value = trend.map((t: any) => t.month)
    incidentCounts.value = trend.map((t: any) => t.count)
    incidentSevere.value = trend.map((t: any) => t.severe_count)
    incidentLoaded.value = true
    nextTick(() => { initIncidentChart() })
    
    // 预警列表
    // alertRes 同样已被拦截器解包为数组本身
    alerts.value = (Array.isArray(alertRes) ? alertRes : []).slice(0, 8).map((a: any) => ({
      id: a.alert_id,
      title: a.title,
      dept: a.dept_name || '未知科室',
      time: a.created_at || '刚刚',
      dot: alertDot(a),
    }))
  } catch {
    incidentLoaded.value = true  // CM-007: 失败仅置已加载，预警区保持空态
  }
  alertsLoaded.value = true
}

onMounted(() => {
  if (!auth.isLoggedIn) router.push('/login')
  tick()
  timer = setInterval(tick, 30000)
  loadDashboard()
  nextTick(() => { window.addEventListener('resize', handleResize) })
  window.addEventListener('message', handleServiceMessage)
})
onUnmounted(() => {
  if (timer !== null) { clearInterval(timer); timer = null }
  stopAllAuthTimers()
  window.removeEventListener('resize', handleResize)
  window.removeEventListener('message', handleServiceMessage)
  incidentChart?.dispose()
})

// watch feedLayout to re-render if needed
watch(feedLayout, () => {})
</script>

<style scoped>
.portal { min-height: 100vh; background: #f8fafc; }

/* ===== 顶栏 ===== */
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  height: 52px; padding: 0 24px;
  background: #fff; border-bottom: 1px solid #e8ecf1;
  position: sticky; top: 0; z-index: 100;
}
.topbar-left { display: flex; align-items: center; gap: 12px; }
.brand-logo { display: flex; align-items: center; gap: 8px; }
.brand-logo svg { color: #3b82f6; }
.brand-text { font-size: 15px; font-weight: 700; color: #0f172a; letter-spacing: .2px; }
.topbar-sep { width: 1px; height: 16px; background: #e2e8f0; }
.topbar-tab {
  padding: 2px 10px; background: rgba(59,130,246,.08); color: #3b82f6;
  border-radius: 4px; font-size: 12px; font-weight: 600;
}
.topbar-right { display: flex; align-items: center; gap: 10px; }
.clock { font-size: 12px; color: #94a3b8; font-variant-numeric: tabular-nums; }
.user-pill { display: flex; align-items: center; gap: 6px; padding: 3px 8px; border-radius: 6px; cursor: pointer; transition: background .15s; }
.user-pill:hover { background: #f1f5f9; }
.avatar {
  width: 28px; height: 28px; border-radius: 6px;
  background: linear-gradient(135deg, #3b82f6, #60a5fa);
  color: #fff; font-size: 12px; font-weight: 600;
  display: flex; align-items: center; justify-content: center;
}
.uname { font-size: 13px; color: #475569; font-weight: 500; }
.exit-btn { color: #94a3b8 !important; font-size: 13px; padding: 4px 8px; }
.exit-btn:hover { color: #ef4444 !important; background: rgba(239,68,68,.05); }

/* ===== 主体 ===== */
.main { max-width: 1360px; margin: 0 auto; padding: 20px 24px 40px; }

/* ===== 页面标题 ===== */
.page-header {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 20px;
}
.page-title-wrap { display: flex; align-items: center; gap: 8px; }
.page-title-icon { color: #3b82f6; }
.page-title { font-size: 18px; font-weight: 700; color: #0f172a; margin: 0; }
.page-subtitle { font-size: 13px; color: #94a3b8; }

/* ===== KPI 6卡片 ===== */
.kpi-row {
  display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 20px;
}
.kpi-card {
  background: #fff; border-radius: 10px; padding: 16px 16px 14px;
  border: 1px solid #e8ecf1; transition: all .2s cubic-bezier(.16,1,.3,1);
  cursor: default;
}
.kpi-card:hover { box-shadow: 0 4px 12px rgba(15,23,42,.07); transform: translateY(-1px); border-color: transparent; }

.kpi-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.kpi-icon { width: 28px; height: 28px; border-radius: 7px; display: flex; align-items: center; justify-content: center; }
.kpi-trend { font-size: 11px; font-weight: 600; padding: 2px 7px; border-radius: 10px; }
.kpi-trend.up  { color: #10b981; background: rgba(16,185,129,.08); }
.kpi-trend.down{ color: #ef4444; background: rgba(239,68,68,.08); }

.kpi-value { font-size: 26px; font-weight: 700; color: #0f172a; line-height: 1.1; font-variant-numeric: tabular-nums; }
.kpi-unit  { font-size: 14px; font-weight: 400; color: #94a3b8; margin-left: 1px; }
.kpi-label { font-size: 12px; color: #94a3b8; margin-top: 4px; font-weight: 500; }

/* 各颜色变体 */
.accent-blue  .kpi-icon  { background: rgba(59,130,246,.08);  color: #3b82f6; }
.accent-green .kpi-icon  { background: rgba(16,185,129,.08); color: #10b981; }
.accent-amber .kpi-icon  { background: rgba(245,158,11,.08); color: #f59e0b; }
.accent-purple .kpi-icon { background: rgba(139,92,246,.08); color: #8b5cf6; }
.accent-red   .kpi-icon  { background: rgba(239,68,68,.08);  color: #ef4444; }
.accent-cyan  .kpi-icon  { background: rgba(6,182,212,.08);  color: #06b6d4; }

/* ===== 内容行 ===== */
.content-row {
  display: grid; grid-template-columns: 1fr 340px; gap: 16px; margin-bottom: 24px;
}

/* 通用面板头 */
.panel-head {
  display: flex; align-items: center; gap: 8px;
  padding: 14px 18px 12px; border-bottom: 1px solid #f1f5f9;
}
.panel-head-line { width: 3px; height: 14px; background: #3b82f6; border-radius: 2px; flex-shrink: 0; }
.panel-head-title { font-size: 14px; font-weight: 600; color: #0f172a; }
.total-badge { font-size: 11px; color: #ef4444; background: rgba(239,68,68,.06); padding: 1px 7px; border-radius: 99px; margin-left: auto; }

/* 左侧图表 */
.chart-panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden;
}
.chart-wrap { padding: 12px 12px 4px; min-height: 300px; }

/* 右侧列 */
.right-col { display: flex; flex-direction: column; gap: 16px; }

/* 资质预警面板 */
.alert-panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden;
}
.alert-cards { display: flex; gap: 8px; padding: 14px 16px; }
.alert-mini {
  flex: 1; padding: 12px 8px; border-radius: 8px; text-align: center;
  border: 1px solid transparent;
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

/* 最新预警面板 */
.feed-panel {
  background: #fff; border-radius: 10px; border: 1px solid #e8ecf1; overflow: hidden; flex: 1;
}
.feed-toggle {
  font-size: 11px; color: #3b82f6; cursor: pointer; padding: 1px 6px; border-radius: 3px;
  transition: background .15s;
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

/* compact 模式：三角箭头 */
.feed-compact .feed-tri {
  width: 0; height: 0;
  border-top: 4px solid transparent; border-bottom: 4px solid transparent;
  border-left: 5px solid; flex-shrink: 0; margin-top: 4px;
}
.feed-compact .feed-body { flex: 1; min-width: 0; }
.feed-compact .feed-title { font-size: 13px; color: #334155; font-weight: 500; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.feed-compact .feed-meta  { font-size: 11px; color: #94a3b8; margin-top: 2px; }

/* spacious 模式：卡片 */
.feed-spacious .feed-list { max-height: none; overflow: visible; }
.feed-spacious .feed-item { padding: 12px 16px; border-radius: 8px; border: 1px solid #f1f5f9; margin: 0 8px 6px; }
.feed-spacious .feed-item:hover { border-color: #3b82f6; background: rgba(59,130,246,.02); }
.feed-spacious .feed-tri { display: none; }
.feed-spacious .feed-title { font-size: 13px; color: #1e293b; line-height: 1.5; }
.feed-spacious .feed-meta  { font-size: 11px; color: #94a3b8; margin-top: 4px; }

/* timeline 模式 */
.feed-timeline .feed-item { align-items: flex-start; padding: 10px 16px; }
.feed-timeline .feed-tri { margin-top: 5px; }
.feed-timeline .feed-title { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.feed-timeline .feed-meta { display: none; }

/* ===== 应用服务 ===== */
.svc-section { }
.svc-head {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 14px;
}
.svc-label { display: flex; align-items: center; gap: 7px; }
.svc-bar { width: 3px; height: 13px; background: #3b82f6; border-radius: 2px; }
.svc-title { font-size: 14px; font-weight: 700; color: #0f172a; }
.svc-hint { font-size: 12px; color: #94a3b8; }

.svc-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }

.svc-card {
  background: #fff; border-radius: 10px; padding: 18px 20px;
  border: 1px solid #e8ecf1; cursor: pointer;
  transition: all .2s cubic-bezier(.16,1,.3,1);
}
.svc-card:hover { box-shadow: 0 4px 14px rgba(15,23,42,.08); transform: translateY(-2px); border-color: transparent; }
.svc-card:focus-visible { outline: 2px solid #3b82f6; outline-offset: 2px; }

.svc-card-head { display: flex; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
.svc-ico {
  width: 36px; height: 36px; border-radius: 9px;
  display: flex; align-items: center; justify-content: center; color: #fff; flex-shrink: 0;
}
.svc-card-info { flex: 1; min-width: 0; }
.svc-name { font-size: 14px; font-weight: 600; color: #0f172a; margin: 0 0 3px; }
.svc-desc { font-size: 11px; color: #94a3b8; line-height: 1.4; }

.svc-actions { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; }
.svc-action-btn {
  padding: 6px 0; border: 1px solid #e8ecf1; border-radius: 6px;
  background: #f8fafc; color: #64748b; font-size: 12px; font-weight: 500;
  cursor: pointer; transition: all .15s; text-align: center;
}
.svc-action-btn:hover { background: rgba(59,130,246,.05); border-color: rgba(59,130,246,.2); color: #3b82f6; }

/* 响应式 */
@media (max-width: 1200px) {
  .kpi-row { grid-template-columns: repeat(3, 1fr); }
  .content-row { grid-template-columns: 1fr; }
  .svc-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 768px) {
  .main { padding: 12px 16px 24px; }
  .kpi-row { grid-template-columns: repeat(2, 1fr); }
  .svc-grid { grid-template-columns: 1fr; }
  .topbar { padding: 0 12px; }
  .topbar-tab { display: none; }
}
</style>
