<template>
  <div class="page-container">
    <!-- 搜索过滤 -->
    <el-card shadow="never" class="filter-card">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="维度">
          <el-select v-model="filters.dimension" placeholder="全部维度" clearable style="width:140px" @change="handleFilter">
            <el-option v-for="d in dimensionList" :key="d" :label="d" :value="d" />
          </el-select>
        </el-form-item>
        <el-form-item label="国家监测">
          <el-select v-model="filters.monitor" placeholder="全部" clearable style="width:100px" @change="handleFilter">
            <el-option label="是" :value="1" />
            <el-option label="否" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="搜索指标名称" clearable style="width:200px" @keyup.enter="handleFilter" @clear="handleFilter" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleFilter">查询</el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 维度折叠面板 -->
    <el-collapse v-model="activeDims" accordion class="mt-md">
      <el-collapse-item v-for="dim in filteredDimensions" :key="dim.dimension" :title="dimTitle(dim)" :name="dim.dimension">
        <template #title>
          <div class="collapse-title-wrap">
            <span class="collapse-dim-name">{{ dim.dimension }}</span>
            <el-tag size="small" type="info">{{ dim.count }}项指标</el-tag>
            <el-tag v-if="dim.monitorCount" size="small" type="danger">国家监测 {{ dim.monitorCount }}项</el-tag>
            <span class="collapse-avg">平均得分 <b>{{ dim.avgScore }}分</b></span>
          </div>
        </template>
        <el-table :data="dim.indicators" stripe border size="small" style="width:100%">
          <el-table-column label="编码" width="90">
            <template #default="{ row }">
              <span style="font-family:monospace;font-size:12px;color:#64748b">{{ row.indicator_code }}</span>
            </template>
          </el-table-column>
          <el-table-column label="指标名称" min-width="220">
            <template #default="{ row }">
              <div style="display:flex;align-items:center;gap:6px">
                <el-tag v-if="row.is_national_monitor" size="small" type="danger" effect="dark">国监</el-tag>
                <span style="font-weight:500">{{ row.indicator_name }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="unit" label="单位" width="50" align="center" />
          <el-table-column prop="target_value" label="目标值" width="80">
            <template #default="{ row }"><span style="font-size:12px">{{ row.target_value }}</span></template>
          </el-table-column>
          <el-table-column prop="direction" label="导向" width="70" align="center">
            <template #default="{ row }">
              <el-tag :type="row.direction === '越高越好' ? 'success' : row.direction === '越低越好' ? 'warning' : 'info'" size="small" effect="plain">
                {{ row.direction === '越高越好' ? '↑' : row.direction === '越低越好' ? '↓' : '→' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="得分" width="90" align="center">
            <template #default="{ row }">
              <span :style="{ fontWeight:700, color: scoreColor(row.score) }">{{ row.score ?? '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="scoreType(row.status)" size="small" effect="plain">{{ row.status || '未评' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="全国排名" width="90" align="center">
            <template #default="{ row }">
              <span v-if="row.rank_national" :style="{ color: row.rank_national <= 500 ? '#10b981' : '#64748b', fontSize:12 }">#{{ row.rank_national }}</span>
              <span v-else style="color:#cbd5e1">-</span>
            </template>
          </el-table-column>
          <el-table-column label="趋势" width="70" align="center">
            <template #default="{ row }">
              <span :style="{ color: row.trend === '上升' ? '#10b981' : row.trend === '下降' ? '#ef4444' : '#94a3b8', fontSize:13 }">
                {{ row.trend === '上升' ? '↑' : row.trend === '下降' ? '↓' : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="80" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="viewDetail(row.id)">详情</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-collapse-item>
    </el-collapse>

    <el-empty v-if="!loading && filteredDimensions.length === 0" description="暂无考核指标数据" :image-size="80" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { getPHAssessmentIndicators, type PHDimensionGroup } from '@/api/assessment'
import { useRouter } from 'vue-router'

const router = useRouter()
const loading = ref(false)
const allDimensions = ref<PHDimensionGroup[]>([])
const activeDims = ref<string[]>([])

const filters = ref({ dimension: '', monitor: null as number | null, keyword: '' })

const dimensionList = computed(() => [...new Set(allDimensions.value.map(d => d.dimension))])

const filteredDimensions = computed(() => {
  let list = allDimensions.value
  if (filters.value.dimension) list = list.filter(d => d.dimension === filters.value.dimension)
  return list
})

function dimTitle(dim: PHDimensionGroup) {
  return `${dim.dimension} · ${dim.count}项 · 均分${dim.avgScore}分`
}

function scoreColor(score: number | null | undefined): string {
  if (score == null) return '#94a3b8'
  if (score >= 90) return '#10b981'
  if (score >= 75) return '#3b82f6'
  if (score >= 60) return '#f59e0b'
  return '#ef4444'
}

function scoreType(status: string | null | undefined): string {
  if (status === '优秀') return 'success'
  if (status === '达标') return ''
  if (status === '待改进') return 'warning'
  if (status === '不达标') return 'danger'
  return 'info'
}

function handleFilter() { /* 按维度分组已在 computed 中处理 */ }
function handleReset() { filters.value = { dimension: '', monitor: null, keyword: '' } }

function viewDetail(id: number) {
  router.push({ path: '/accreditation/indicators', query: { id: String(id), from: 'assessment' } })
}

async function loadData() {
  loading.value = true
  try {
    const res = await getPHAssessmentIndicators()
    allDimensions.value = res.dimensions
    if (res.dimensions.length > 0) activeDims.value = [res.dimensions[0].dimension]
  } finally { loading.value = false }
}

onMounted(() => loadData())
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.filter-card { border-radius: 10px; }
.filter-form { display: flex; flex-wrap: wrap; align-items: center; }

.collapse-title-wrap {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
}
.collapse-dim-name { font-size: 14px; font-weight: 600; color: #1e293b; }
.collapse-avg { font-size: 13px; color: #64748b; margin-left: auto; }
.collapse-avg b { color: #3b82f6; }

:deep(.el-collapse-item__header) {
  height: 48px; line-height: 48px; padding: 0 16px;
  border-bottom: 1px solid #f1f5f9;
}
:deep(.el-collapse-item__wrap) {
  border-bottom: none;
}
:deep(.el-collapse-item__content) {
  padding-bottom: 0;
}
</style>
