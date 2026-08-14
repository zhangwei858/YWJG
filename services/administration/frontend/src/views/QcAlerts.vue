<template>
  <div class="qc-alerts-page page-container">
    <!-- 渐变统计卡片区（3张） -->
    <el-row :gutter="16" v-loading="loading">
      <el-col :span="8">
        <el-card shadow="never" class="stat-card stat-card-red" :style="{ background: 'linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(239,68,68,0.12)">
              <el-icon :size="24" color="#ef4444"><Warning /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#ef4444">{{ pending }}</div>
              <div class="stat-label">未处理</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never" class="stat-card stat-card-blue" :style="{ background: 'linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(91,110,245,0.12)">
              <el-icon :size="24" color="#5b6ef5"><Clock /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#5b6ef5">{{ processing }}</div>
              <div class="stat-label">处理中</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="never" class="stat-card stat-card-green" :style="{ background: 'linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%)' }">
          <div class="stat-card-inner">
            <div class="stat-icon" style="background:rgba(16,185,129,0.12)">
              <el-icon :size="24" color="#10b981"><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value" style="color:#10b981">{{ closed }}</div>
              <div class="stat-label">已关闭</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 主卡片：分段筛选 + 预警列表 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>预警列表（{{ total }} 条）</span>
          <el-segmented v-model="filters.status" :options="['全部','未处理','处理中','已关闭']" style="font-size:13px" @change="handleFilter" />
        </div>
      </template>
      <el-table v-loading="loading" :data="alerts" stripe border size="small">
        <el-table-column type="index" label="#" width="40" :index="(idx: number) => (page - 1) * pageSize + idx + 1" />
        <!-- 预警标题带色条 -->
        <el-table-column label="预警标题" min-width="200">
          <template #default="{ row }">
            <div class="alert-title-bar" :class="'alert-' + row.level">
              <span class="alert-title-text">{{ row.title }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="message" label="预警内容" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span style="color:#64748b;font-size:12px">{{ row.message || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="dept_name" label="科室" width="90" />
        <!-- 级别列 Tag -->
        <el-table-column label="级别" width="70">
          <template #default="{ row }">
            <el-tag :color="levelColor(row.level)" effect="dark" size="small">{{ row.level }}</el-tag>
          </template>
        </el-table-column>
        <!-- 状态列带图标 -->
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain">
              <el-icon :size="11" style="margin-right:3px"><component :is="statusIcon(row.status)" /></el-icon>
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="handler" label="处理人" width="80" />
        <el-table-column prop="created_at" label="创建时间" width="150">
          <template #default="{ row }">{{ row.created_at?.slice(0, 16) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="70" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status !== '已关闭'" link type="primary" size="small" @click="openHandle(row)">处理</el-button>
            <el-button v-else link type="default" size="small" disabled>已关闭</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="total > 0"
        style="margin-top:12px;justify-content:flex-end"
        layout="total, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        @current-change="handlePageChange"
      />
      <el-empty v-else-if="!loading" description="暂无预警" :image-size="60" />
    </el-card>

    <!-- 处理弹窗 -->
    <el-dialog v-model="dialogVisible" width="480px" destroy-on-close>
      <template #header>
        <div class="dialog-header">
          <el-icon color="#5b6ef5"><Bell /></el-icon>
          <span>处理预警</span>
        </div>
      </template>
      <template v-if="currentAlert">
        <div :style="{ background: levelBg(currentAlert.level), padding: '10px 14px', borderRadius: 8, marginBottom: 16, borderLeft: '4px solid ' + levelColor(currentAlert.level) }">
          <el-space>
            <el-tag :color="levelColor(currentAlert.level)">{{ currentAlert.level }}</el-tag>
            <strong>{{ currentAlert.title }}</strong>
          </el-space>
          <div v-if="currentAlert.message" style="margin-top:6px;color:#64748b;font-size:13px">{{ currentAlert.message }}</div>
        </div>
        <el-form :model="form" label-width="80px">
          <el-form-item label="处理人" required>
            <el-input v-model="form.handler" placeholder="请输入处理人姓名" />
          </el-form-item>
          <el-form-item label="处理状态" required>
            <el-select v-model="form.status" style="width:100%">
              <el-option label="处理中" value="处理中" />
              <el-option label="已关闭" value="已关闭" />
            </el-select>
          </el-form-item>
        </el-form>
      </template>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitHandle">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { Warning, Clock, CircleCheck, Bell } from '@element-plus/icons-vue'
import { getQcAlerts, handleQcAlert, type QcAlert } from '@/api/qcAlerts'

const loading = ref(false)
const alerts = ref<QcAlert[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(15)

const filters = reactive({ level: '' as string, status: '全部' as string })
const dialogVisible = ref(false)
const currentAlert = ref<QcAlert | null>(null)
const submitting = ref(false)
const form = reactive({ handler: '', status: '处理中' as string })

const pending = computed(() => alerts.value.filter(a => a.status === '未处理').length)
const processing = computed(() => alerts.value.filter(a => a.status === '处理中').length)
const closed = computed(() => alerts.value.filter(a => a.status === '已关闭').length)

const levelColors: Record<string, string> = { '红色': '#ef4444', '橙色': '#f59e0b', '黄色': '#eab308' }
const levelBgs: Record<string, string> = { '红色': '#fef2f2', '橙色': '#fff7ed', '黄色': '#fefce8' }

function levelColor(l: string) { return levelColors[l] || '#64748b' }
function levelBg(l: string) { return levelBgs[l] || '#f8fafc' }

function statusType(s: string) {
  if (s === '未处理') return 'danger'
  if (s === '处理中') return 'warning'
  return 'success'
}

function statusIcon(s: string) {
  if (s === '未处理') return Warning
  if (s === '处理中') return Clock
  return CircleCheck
}

async function loadAlerts() {
  loading.value = true
  try {
    const res = await getQcAlerts({
      page: page.value,
      page_size: pageSize.value,
      level: filters.level || undefined,
      status: filters.status === '全部' ? undefined : filters.status,
    })
    alerts.value = res.data
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function handleFilter() { page.value = 1; loadAlerts() }
function handlePageChange(newPage: number) { page.value = newPage; loadAlerts() }

function openHandle(alert: QcAlert) {
  currentAlert.value = alert
  form.handler = alert.handler || ''
  form.status = alert.status === '已关闭' ? '已关闭' : '处理中'
  dialogVisible.value = true
}

async function submitHandle() {
  if (!currentAlert.value || !form.handler) return
  submitting.value = true
  try {
    await handleQcAlert(currentAlert.value.id, { handler: form.handler, status: form.status })
    dialogVisible.value = false
    loadAlerts()
  } finally {
    submitting.value = false
  }
}

onMounted(() => loadAlerts())
</script>

<style scoped>
.mt-md { margin-top: 16px; }
.page-container {
  padding: 0 0 24px;
  animation: fadeInUp 0.5s cubic-bezier(0.16, 1, 0.3, 1);
}
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}

/* 统计卡 */
.stat-card {
  border-radius: 12px !important;
  overflow: hidden;
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.4s;
}
.stat-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 28px rgba(30,41,59,0.12) !important;
}
.stat-card::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.6), transparent);
  opacity: 0; transition: opacity 0.4s;
}
.stat-card:hover::before { opacity: 1; }
.stat-card-inner { display: flex; align-items: center; gap: 14px; }
.stat-icon {
  width: 52px; height: 52px; border-radius: 12px;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.stat-info { flex: 1; }
.stat-value { font-size: 28px; font-weight: 700; line-height: 1.2; }
.stat-label { font-size: 12px; color: #94a3b8; margin-top: 2px; }

/* 预警标题色条 */
.alert-title-bar {
  display: flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 600;
  font-size: 13px;
}
.alert-title-bar.alert-red    { background: linear-gradient(135deg, #fef2f2, #fff); border-left: 4px solid #ef4444; }
.alert-title-bar.alert-orange { background: linear-gradient(135deg, #fff7ed, #fff); border-left: 4px solid #f59e0b; }
.alert-title-bar.alert-yellow { background: linear-gradient(135deg, #fefce8, #fff); border-left: 4px solid #eab308; }
.alert-title-text { flex: 1; }

/* 弹窗 */
.dialog-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
}

:deep(.el-segmented) { --el-border-radius-base: 6px; }
</style>
