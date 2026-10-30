<template>
  <div class="page-container">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="mb-md" v-if="stats">
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="kpi-value" style="color: var(--primary)">{{ stats.batches.today_total }}</div>
          <div class="kpi-label">今日批次（失败 {{ stats.batches.today_failed }}）</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="kpi-value" style="color: var(--cyan)">
            {{ stats.batches.week_total }}
          </div>
          <div class="kpi-label">近 7 日批次（失败 {{ stats.batches.week_failed }}）</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="kpi-value" style="color: var(--emerald)">
            {{ stats.sync_enabled }}/{{ stats.sync_total }}
          </div>
          <div class="kpi-label">同步任务启用（{{ stats.sync_failed }} 个上次失败）</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="never" class="stat-card">
          <div class="kpi-value" style="color: var(--violet)">
            {{ stats.consume_enabled }}/{{ stats.consume_total }}
          </div>
          <div class="kpi-label">消费任务启用（{{ stats.consume_failed }} 个上次失败）</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">批次运行记录</span>
          <div class="search-bar" style="margin-bottom: 0">
            <el-radio-group v-model="typeFilter" @change="onFilterChange">
              <el-radio-button value="">全部</el-radio-button>
              <el-radio-button value="sync">同步</el-radio-button>
              <el-radio-button value="consume">消费</el-radio-button>
            </el-radio-group>
            <el-button icon="Refresh" @click="refreshAll">刷新</el-button>
          </div>
        </div>
      </template>

      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="id" label="批次" width="80" />
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.task_type === 'sync' ? 'primary' : 'violet'">
              {{ row.task_type === 'sync' ? '同步' : '消费' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="task_code" label="任务编码" min-width="170" class-name="mono" />
        <el-table-column prop="view_code" label="视图" min-width="130">
          <template #default="{ row }">
            <span class="mono">{{ row.view_code || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="触发" width="80">
          <template #default="{ row }">
            <span class="text-secondary">{{ triggerName(row.trigger_type) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="statusTag(row.status)">{{ statusName(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="rows_scanned" label="扫描行" width="90" align="right" />
        <el-table-column prop="rows_upserted" label="写入行" width="90" align="right" />
        <el-table-column label="开始时间" width="145">
          <template #default="{ row }">
            <span style="font-size: 12px">{{ fmtFull(row.started_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="耗时" width="90">
          <template #default="{ row }">
            <span v-if="row.duration_ms != null" class="text-secondary">{{ fmtDuration(row.duration_ms) }}</span>
            <span v-else class="text-secondary">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button
              link type="primary" size="small"
              :disabled="!auth.hasPerm('df:batch:operate')"
              @click="openChecks(row)"
            >对账</el-button>
            <el-button
              v-if="row.task_type === 'sync'"
              link type="warning" size="small"
              :disabled="!auth.hasPerm('df:batch:operate')"
              @click="onRerun(row)"
            >重跑</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 改前固定取前 200 条且不报总数：第 201 条批次在界面上不存在 -->
      <el-pagination
        class="mt-md"
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[50, 100, 200]"
        @current-change="onPageChange"
        @size-change="onSizeChange"
      />
    </el-card>

    <!-- 对账弹窗 -->
    <el-dialog v-model="checksVisible" :title="`批次 ${currentBatch?.id} 对账结果`" width="720px" destroy-on-close>
      <div class="mb-md">
        <el-button
          type="primary" size="small"
          :loading="checking"
          :disabled="!auth.hasPerm('df:batch:operate')"
          @click="onRunChecks"
        >执行对账检查</el-button>
      </div>
      <el-table :data="checkResults" stripe size="small">
        <el-table-column prop="check_type" label="检查项" min-width="140" class-name="mono" />
        <el-table-column label="结果" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="checkTag(row.passed)">{{ checkName(row.passed) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="expect_value" label="期望值" min-width="90" />
        <el-table-column prop="actual_value" label="实际值" min-width="90" />
        <el-table-column label="说明" min-width="180">
          <template #default="{ row }">
            <span class="text-secondary" style="font-size: 12px">{{ row.note || '-' }}</span>
          </template>
        </el-table-column>
      </el-table>
      <el-alert
        v-if="currentBatch?.error_summary"
        class="mt-md"
        type="error"
        :closable="false"
        show-icon
        :title="currentBatch.error_summary"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import dayjs from 'dayjs'
import {
  listBatches, getBatchStats, getBatchChecks, runBatchChecks, rerunBatch,
  type BatchRow, type BatchStats, type CheckResult,
} from '@/api/batches'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const stats = ref<BatchStats | null>(null)
const rows = ref<BatchRow[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(100)
const typeFilter = ref('')
let timer: number | undefined

const checksVisible = ref(false)
const checking = ref(false)
const currentBatch = ref<BatchRow | null>(null)
const checkResults = ref<CheckResult[]>([])

function fmtFull(t: string | null): string {
  return t ? dayjs(t).format('MM-DD HH:mm:ss') : '-'
}

function fmtDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  return `${Math.floor(ms / 60000)}m${Math.floor((ms % 60000) / 1000)}s`
}

const STATUS_NAMES: Record<string, string> = {
  running: '执行中', success: '成功', failed: '失败', partial: '部分成功',
  // B7b 新增的两个真实状态：手动触发先落排队行（DF-031），overlap 会记跳过批次（DF-008）。
  // 少了名字，运维分不清"这一轮没跑"和"这一轮跑挂了"。
  queued: '排队中', skipped: '已跳过',
}
const STATUS_TAGS: Record<string, string> = {
  running: 'primary', success: 'success', failed: 'danger', partial: 'warning',
  queued: 'info', skipped: 'warning',
}
function statusName(s: string) { return STATUS_NAMES[s] || s }
function statusTag(s: string) { return STATUS_TAGS[s] || 'info' }

// passed=null 是"这项本批不可对账"（失败/跳过批次、目标表无唯一键），
// 既不能算通过也不能算不一致
function checkName(passed: boolean | null) {
  return passed === null ? '无可对账' : passed ? '通过' : '不一致'
}
function checkTag(passed: boolean | null) {
  return passed === null ? 'info' : passed ? 'success' : 'danger'
}

function triggerName(t: string): string {
  return t === 'manual' ? '手动' : t === 'cron' || t === 'schedule' ? '调度' : t
}

async function loadStats() {
  stats.value = await getBatchStats()
}

async function loadBatches() {
  loading.value = true
  try {
    const res = await listBatches({
      task_type: typeFilter.value || undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    rows.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  loadBatches()
}

function onPageChange(p: number) {
  page.value = p
  loadBatches()
}

function onSizeChange(size: number) {
  pageSize.value = size
  page.value = 1
  loadBatches()
}

function refreshAll() {
  loadStats()
  loadBatches()
}

async function openChecks(row: BatchRow) {
  currentBatch.value = row
  checkResults.value = await getBatchChecks(row.id)
  checksVisible.value = true
}

async function onRunChecks() {
  if (!currentBatch.value) return
  checking.value = true
  try {
    const res = await runBatchChecks(currentBatch.value.id)
    checkResults.value = res
    const na = res.filter((r) => r.passed === null).length
    ElMessage.success(na
      ? `完成 ${res.length} 项检查，其中 ${na} 项本批不可对账`
      : `完成 ${res.length} 项对账检查`)
  } finally {
    checking.value = false
  }
}

async function onRerun(row: BatchRow) {
  const res = await rerunBatch(row.id)
  ElMessage.success(`已创建重跑批次 #${res.batch_id}，稍后可在本页查看`)
  setTimeout(loadBatches, 1500)
}

onMounted(() => {
  refreshAll()
  timer = window.setInterval(refreshAll, 15000)
})

onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
</style>
