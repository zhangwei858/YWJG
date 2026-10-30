<template>
  <div class="med-admin-page">
    <el-row :gutter="16" v-loading="loading">
      <!-- 统计卡片区 -->
      <el-col v-for="kpi in kpis" :key="kpi.label" :xs="24" :sm="12" :md="12" :lg="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-card-inner">
            <div class="stat-icon" :style="{ background: kpi.bg }">
              <el-icon :size="28" :color="kpi.color"><component :is="kpi.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" :style="{ color: kpi.color }">{{ kpi.value }}</div>
              <div class="stat-label">{{ kpi.label }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 旗舰版模块卡片 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>旗舰版功能模块</span>
          <el-tag type="warning" effect="dark">Flagship</el-tag>
        </div>
      </template>
      <el-row :gutter="16">
        <el-col v-for="mod in flagship" :key="mod.id" :xs="24" :sm="12" :md="8" :lg="6" style="margin-bottom:12px">
          <el-card shadow="hover" class="module-card" hoverable @click="openModule(mod)">
            <div class="module-icon">{{ mod.module_index }}.</div>
            <div class="module-name">{{ mod.module_name }}</div>
            <div class="module-meta">
              <el-tag size="small" type="info">{{ mod.functions.length }} 功能组</el-tag>
              <el-tag v-if="mod.is_required" size="small" type="danger">必选</el-tag>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <!-- 安全版模块卡片 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>安全版功能模块</span>
          <el-tag type="success" effect="dark">Safety</el-tag>
        </div>
      </template>
      <el-row :gutter="16">
        <el-col v-for="mod in safety" :key="mod.id" :xs="24" :sm="12" :md="8" :lg="6" style="margin-bottom:12px">
          <el-card shadow="hover" class="module-card" @click="openModule(mod)">
            <div class="module-icon" style="background:rgba(16,185,129,0.12);color:#10b981">{{ mod.module_index }}.</div>
            <div class="module-name">{{ mod.module_name }}</div>
            <div class="module-meta">
              <el-tag size="small" type="success">{{ mod.functions.length }} 功能组</el-tag>
              <el-tag v-if="mod.is_required" size="small" type="danger">必选</el-tag>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <!-- 模块活动抽屉 -->
    <el-drawer v-model="drawerVisible" :title="`模块详情 - ${currentModule?.module_name || ''}`" size="560px" destroy-on-close>
      <template v-if="currentModule">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="模块编号">{{ currentModule.module_index }}.</el-descriptions-item>
          <el-descriptions-item label="版本">{{ currentModule.version === 'flagship' ? '旗舰版' : '安全版' }}</el-descriptions-item>
          <el-descriptions-item label="是否必选">{{ currentModule.is_required ? '是' : '否' }}</el-descriptions-item>
          <el-descriptions-item label="功能组数">{{ currentModule.functions.length }}</el-descriptions-item>
        </el-descriptions>

        <el-divider content-position="left">功能清单</el-divider>
        <el-tree
          :data="functionTree"
          :props="{ label: 'name', children: 'children' }"
          default-expand-all
          node-key="key"
          style="font-size:13px"
        />

        <el-divider content-position="left">运行活动</el-divider>
        <el-table v-loading="actLoading" :data="activities" stripe border size="small" max-height="300">
          <el-table-column prop="activity_type" label="类型" width="100">
            <template #default="{ row }"><el-tag size="small">{{ row.activity_type }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="title" label="标题" min-width="160" show-overflow-tooltip />
          <el-table-column prop="status" label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="actStatusType(row.status)" size="small">{{ row.status }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="priority" label="优先级" width="70">
            <template #default="{ row }">
              <el-tag v-if="row.priority === '高'" type="danger" size="small">高</el-tag>
              <el-tag v-else size="small">普通</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="responsible_person" label="负责人" width="90" />
          <el-table-column prop="created_date" label="创建日期" width="100" />
        </el-table>
      </template>
      <el-empty v-else description="暂无模块数据" :image-size="60" />
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Document, Star, Trophy, Operation } from '@element-plus/icons-vue'
import { getMedAdminModules, getModuleActivities, type AdminModule } from '@/api/medAdmin'

const loading = ref(false)
const actLoading = ref(false)
const modules = ref<{ flagship: AdminModule[]; safety: AdminModule[] }>({ flagship: [], safety: [] })
const currentModule = ref<AdminModule | null>(null)
const drawerVisible = ref(false)
const activities = ref<any[]>([])

const kpis = computed(() => {
  const all = [...modules.value.flagship, ...modules.value.safety]
  const totalGroups = all.reduce((s, m) => s + new Set(m.functions.map(f => f.function_name)).size, 0)
  const totalSubs = all.reduce((s, m) => s + m.functions.length, 0)
  const yunnanFirst = all.reduce((s, m) => s + m.functions.filter(f => f.is_yunnan_first).length, 0)
  return [
    { label: '旗舰版模块', value: modules.value.flagship.length, icon: Star, color: '#f59e0b', bg: 'rgba(245,158,11,0.12)' },
    { label: '安全版模块', value: modules.value.safety.length, icon: Operation, color: '#10b981', bg: 'rgba(16,185,129,0.12)' },
    { label: '功能组总数', value: totalGroups, icon: Document, color: '#3b82f6', bg: 'rgba(59,130,246,0.12)' },
    { label: '云南省第一', value: yunnanFirst, icon: Trophy, color: '#8b5cf6', bg: 'rgba(139,92,246,0.12)' },
  ]
})

const flagship = computed(() => modules.value.flagship)
const safety = computed(() => modules.value.safety)

const functionTree = computed(() => {
  if (!currentModule.value) return []
  const groups = new Map<string, Array<{ key: string; name: string }>>()
  currentModule.value.functions.forEach(f => {
    if (!groups.has(f.function_name)) groups.set(f.function_name, [])
    groups.get(f.function_name)!.push({
      key: `${f.function_name}-${f.sub_function_name}`,
      name: `${f.sub_function_name}${f.is_yunnan_first ? ' 🏆云第一' : ''}${f.is_required ? ' (必选)' : ''}${f.quote !== undefined && f.quote > 0 ? ` ¥${f.quote}k` : ''}`,
    })
  })
  return Array.from(groups.entries()).map(([name, children]) => ({
    key: name,
    name,
    children,
  }))
})

function actStatusType(s: string) {
  if (s === '已完成' || s === '已整改') return 'success'
  if (s === '进行中') return 'warning'
  return 'info'
}

function openModule(mod: AdminModule) {
  currentModule.value = mod
  drawerVisible.value = true
  actLoading.value = true
  getModuleActivities(mod.module_index, mod.version)
    .then(res => { activities.value = res.activities || [] })
    .finally(() => { actLoading.value = false })
}

onMounted(async () => {
  loading.value = true
  try {
    const res = await getMedAdminModules()
    modules.value = res
  } catch {
    // 请求类异常已由 request 拦截器统一弹出提示，此处静默避免双弹
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.card-header { display: flex; align-items: center; justify-content: space-between; font-size: 14px; font-weight: 600; color: #1e293b; }
.stat-card { border-radius: 10px; transition: transform 0.2s; }
.stat-card:hover { transform: translateY(-2px); }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon { width: 52px; height: 52px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-info { flex: 1; }
.stat-value { font-size: 26px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.module-card { border-radius: 10px; cursor: pointer; transition: transform 0.2s; }
.module-card:hover { transform: translateY(-2px); }
.module-icon { font-size: 20px; font-weight: 800; color: #3b82f6; margin-bottom: 4px; }
.module-name { font-size: 14px; font-weight: 600; color: #1e293b; margin-bottom: 6px; }
.module-meta { display: flex; gap: 4px; flex-wrap: wrap; }
</style>
