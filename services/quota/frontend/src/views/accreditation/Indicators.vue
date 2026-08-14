<template>
  <div class="indicators-page page-container">
    <!-- ① 统计卡 ×4 -->
    <el-row :gutter="16">
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(91,110,245,0.12)">
              <el-icon :size="24" color="#5b6ef5"><Document /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#5b6ef5">{{ overview?.totalIndicators ?? 0 }}</div>
              <div class="stat-label">指标总数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #f5f3ff 0%, #ede9fe 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(139,92,246,0.12)">
              <el-icon :size="24" color="#8b5cf6"><Key /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#8b5cf6">{{ overview?.keyIndicators ?? 0 }}</div>
              <div class="stat-label">关键指标</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="24" color="#10b981"><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ compliantCount }}</div>
              <div class="stat-label">符合数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card" :style="{ background: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="24" color="#ef4444"><CircleClose /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#ef4444">{{ noncompliantCount }}</div>
              <div class="stat-label">不符合数</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- ② 全宽堆叠柱图 -->
    <el-card shadow="never" class="mt-md">
      <ChartCard title="各章节符合度" :height="340" :option="stackedBarOption" />
    </el-card>

    <!-- ③ 筛选卡 -->
    <el-card shadow="never" class="mt-md">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="搜索">
          <el-input v-model="filters.keyword" placeholder="按名称模糊搜索" clearable style="width:200px" @keyup.enter="handleFilter" @clear="handleFilter" />
        </el-form-item>
        <el-form-item label="部分">
          <el-select v-model="filters.part" placeholder="全部" clearable style="width:140px" @change="handleFilter">
            <el-option v-for="p in [1,2,3,4,5,6,7,8]" :key="p" :label="`第${p}部分`" :value="p" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width:120px" @change="handleFilter">
            <el-option label="符合" value="符合" />
            <el-option label="基本符合" value="基本符合" />
            <el-option label="不符合" value="不符合" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键指标">
          <el-select v-model="filters.isKey" placeholder="全部" clearable style="width:100px" @change="handleFilter">
            <el-option label="是" :value="1" />
            <el-option label="否" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleFilter">查询</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- ④ 指标明细表 -->
    <el-card shadow="never" class="mt-md">
      <template #header><div class="card-header">评审指标明细（{{ filteredIndicators.length }} 条）</div></template>
      <el-table :data="filteredIndicators" stripe border size="small" style="width:100%;overflow-x:auto">
        <el-table-column label="编码" width="110">
          <template #default="{ row }">
            <span style="font-family:monospace;font-size:12px;color:#64748b">{{ row.indicator_code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="指标名称" min-width="180">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:6px">
              <el-icon v-if="row.is_key === 1" color="#f59e0b" :size="14"><Key /></el-icon>
              <span style="font-weight:500">{{ row.indicator_name }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="所属章节" width="120">
          <template #default="{ row }">
            <el-tooltip :content="row.chapter_name" placement="top">
              <span style="font-size:12px;color:#64748b">{{ row.chapter_number }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="类别" width="80" />
        <el-table-column prop="target_value" label="目标值" width="90" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain">
              <el-icon :size="11" style="margin-right:3px"><component :is="statusIcon(row.status)" /></el-icon>
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="符合率" width="100">
          <template #default="{ row }">
            <div style="display:flex;align-items:center;gap:6px">
              <el-progress :percentage="Math.round(row.compliance_rate || 0)" :stroke-color="row.compliance_rate >= 90 ? '#10b981' : row.compliance_rate >= 70 ? '#f59e0b' : '#ef4444'" :stroke-width="6" :show-text="false" style="flex:1" />
              <span :style="{ fontSize:11, fontWeight:600, color: scoreColor(row.compliance_rate) }">{{ Math.round(row.compliance_rate || 0) }}%</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="evaluator" label="评审员" width="80" />
        <el-table-column prop="eval_date" label="评审日期" width="100" />
      </el-table>
      <el-pagination
        v-if="filteredIndicators.length > 0"
        style="margin-top:12px;justify-content:flex-end"
        layout="total, prev, pager, next"
        :total="allIndicators.length"
        :current-page="page"
        :page-size="pageSize"
        @current-change="handlePageChange"
      />
      <el-empty v-else-if="!loading" description="暂无指标" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { Key, CircleCheck, Warning, CircleClose } from '@element-plus/icons-vue'
import { getAccreditationOverview, getAccreditationChapters, type AccreditationOverview, type AccreditationIndicator, type AccreditationChapter } from '@/api/accreditation'
import ChartCard from '@/components/chart/ChartCard.vue'

const loading = ref(false)
const overview = ref<AccreditationOverview | null>(null)
const chapters = ref<AccreditationChapter[]>([])
const allIndicators = ref<AccreditationIndicator[]>([])
const page = ref(1)
const pageSize = ref(20)

const filters = ref({ keyword: '', part: null as number | null, status: '', isKey: null as number | null })

const compliantCount = computed(() => allIndicators.value.filter(i => i.status === '符合').length)
const noncompliantCount = computed(() => allIndicators.value.filter(i => i.status === '不符合').length)

const filteredIndicators = computed(() => {
  let list = allIndicators.value
  if (filters.value.keyword) list = list.filter(i => i.indicator_name.includes(filters.value.keyword))
  if (filters.value.status) list = list.filter(i => i.status === filters.value.status)
  if (filters.value.isKey !== null) list = list.filter(i => i.is_key === filters.value.isKey)
  return list
})

const stackedBarOption = ref<any>(null)

function statusType(s: string) {
  if (s === '符合') return 'success'
  if (s === '基本符合') return 'warning'
  return 'danger'
}
function statusIcon(s: string) {
  if (s === '符合') return CircleCheck
  if (s === '基本符合') return Warning
  return CircleClose
}
function scoreColor(r: number) {
  if (r >= 90) return '#10b981'
  if (r >= 70) return '#f59e0b'
  return '#ef4444'
}

function buildChapterMap(): Record<number, string> {
  const map: Record<number, string> = {}
  chapters.value.forEach(ch => { map[ch.id] = `${ch.chapter_number} ${ch.chapter_name}` })
  return map
}

async function loadData() {
  loading.value = true
  try {
    const [ov, chs] = await Promise.all([getAccreditationOverview(), getAccreditationChapters()])
    overview.value = ov
    chapters.value = chs

    // 展平章节指标
    allIndicators.value = chs.flatMap((ch: any) => ch.sections.flatMap((sec: any) => sec.indicators.map((ind: any) => ({ ...ind, chapter_number: ch.chapter_number, chapter_name: ch.chapter_name }))))

    // 堆叠柱图
    const chapterStats = ov.chapterStats || []
    stackedBarOption.value = {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { data: ['符合', '基本符合', '不符合'], bottom: 0, textStyle: { fontSize: 11, color: '#64748b' } },
      grid: { left: '3%', right: '4%', bottom: '12%', top: '8%', containLabel: true },
      xAxis: { type: 'category', data: chapterStats.map((c: any) => c.chapter_number), axisLabel: { rotate: 30, color: '#64748b' } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
      series: [
        { name: '符合', type: 'bar', stack: 'total', barWidth: '50%', data: chapterStats.map((c: any) => c.compliant), itemStyle: { color: '#10b981', borderRadius: [0, 0, 0, 0] } },
        { name: '基本符合', type: 'bar', stack: 'total', barWidth: '50%', data: chapterStats.map((c: any) => c.partial), itemStyle: { color: '#f59e0b' } },
        { name: '不符合', type: 'bar', stack: 'total', barWidth: '50%', data: chapterStats.map((c: any) => c.noncompliant), itemStyle: { color: '#ef4444', borderRadius: [4, 4, 0, 0] } },
      ],
    }
  } finally {
    loading.value = false
  }
}

function handleFilter() { page.value = 1 }
function handleReset() { filters.value = { keyword: '', part: null, status: '', isKey: null }; page.value = 1 }
function handlePageChange(newPage: number) { page.value = newPage }

function handleResize() { /* ChartCard 内部处理 */ }

onMounted(async () => {
  await loadData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => { window.removeEventListener('resize', handleResize) })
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
.card-header { font-size: 14px; font-weight: 600; color: #1e293b; }
.filter-form { display: flex; flex-wrap: wrap; align-items: center; }
</style>
