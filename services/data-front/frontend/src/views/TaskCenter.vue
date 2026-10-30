<template>
  <div class="page-container">
    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">跑批调度中心</span>
          <el-button
            v-if="auth.hasPerm('df:task:write')"
            :loading="reloading"
            @click="onReloadScheduler"
          >重载调度器</el-button>
        </div>
      </template>

      <el-alert
        class="mb-md"
        type="info"
        :closable="false"
        show-icon
        title="双任务模型：同步任务（HIS→datafront，本服务调度器执行）｜消费任务（datafront→各功能服务，置触发标志由对应服务认领执行）。任务状态落 datafront.df_sync_task / df_consume_task 两张表。"
      />

      <el-tabs v-model="activeTab">
        <!-- 同步任务 -->
        <el-tab-pane label="同步任务（拉取）" name="sync">
          <el-table :data="syncTasks" v-loading="loadingSync" stripe>
            <el-table-column prop="task_code" label="任务编码" min-width="170" class-name="mono" />
            <el-table-column prop="view_name" label="视图" min-width="150" show-overflow-tooltip />
            <el-table-column label="目标表" min-width="160">
              <template #default="{ row }">
                <span class="mono">{{ row.target_table }}</span>
              </template>
            </el-table-column>
            <el-table-column label="Cron" width="110">
              <template #default="{ row }">
                <span class="mono">{{ row.cron_expr }}</span>
              </template>
            </el-table-column>
            <el-table-column label="启用" width="70" align="center">
              <template #default="{ row }">
                <el-switch
                  :model-value="row.enabled === 1"
                  @change="(v: any) => onToggleSync(row, v)"
                  :disabled="!auth.hasPerm('df:task:write')"
                />
              </template>
            </el-table-column>
            <el-table-column label="视图状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.view_status === 'live' ? 'success' : 'info'">
                  {{ row.view_status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="上次状态" width="90">
              <template #default="{ row }">
                <template v-if="row.last_status">
                  <el-tag size="small" :type="batchStatusTag(row.last_status)">{{ statusName(row.last_status) }}</el-tag>
                </template>
                <span v-else class="text-secondary">-</span>
              </template>
            </el-table-column>
            <el-table-column label="上次执行" width="130">
              <template #default="{ row }">
                <span class="text-secondary" style="font-size: 12px">{{ fmt(row.last_run_at) }}</span>
              </template>
            </el-table-column>
            <!-- DF-031：next_run_at 改前只读不写，这一列永远空着，看不出调度器有没有把它排上 -->
            <el-table-column label="下次执行" width="130">
              <template #default="{ row }">
                <span class="text-secondary" style="font-size: 12px">{{ fmt(row.next_run_at) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openSyncEdit(row)">编辑</el-button>
                <el-button
                  link type="success" size="small"
                  :disabled="row.view_status !== 'live' || !auth.hasPerm('df:batch:operate')"
                  @click="onRunNow(row)"
                >立即执行</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 消费任务 -->
        <el-tab-pane label="消费任务（计算）" name="consume">
          <el-table :data="consumeTasks" v-loading="loadingConsume" stripe>
            <el-table-column prop="task_code" label="任务编码" min-width="170" class-name="mono" />
            <el-table-column prop="task_name" label="任务名称" min-width="150" show-overflow-tooltip />
            <el-table-column label="消费服务" width="120">
              <template #default="{ row }">
                <el-tag size="small" type="primary">{{ row.consumer_service }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="Cron" width="110">
              <template #default="{ row }">
                <span class="mono">{{ row.cron_expr }}</span>
              </template>
            </el-table-column>
            <el-table-column label="依赖同步任务" min-width="160">
              <template #default="{ row }">
                <span class="mono">{{ row.depends_on_task_code || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="启用" width="70" align="center">
              <template #default="{ row }">
                <el-switch
                  :model-value="row.enabled === 1"
                  @change="(v: any) => onToggleConsume(row, v)"
                  :disabled="!auth.hasPerm('df:task:write')"
                />
              </template>
            </el-table-column>
            <el-table-column label="待触发" width="80" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.trigger_requested === 1" size="small" type="warning">待认领</el-tag>
                <span v-else class="text-secondary">-</span>
              </template>
            </el-table-column>
            <el-table-column label="上次状态" width="90">
              <template #default="{ row }">
                <template v-if="row.last_status">
                  <el-tag size="small" :type="batchStatusTag(row.last_status)">{{ statusName(row.last_status) }}</el-tag>
                </template>
                <span v-else class="text-secondary">-</span>
              </template>
            </el-table-column>
            <el-table-column label="上次结果" min-width="220" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="text-secondary" style="font-size: 12px">{{ row.last_message || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openConsumeEdit(row)">编辑</el-button>
                <el-button
                  link type="success" size="small"
                  :disabled="!auth.hasPerm('df:batch:operate')"
                  @click="onTriggerConsume(row)"
                >手动触发</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 同步任务编辑弹窗 -->
    <el-dialog v-model="syncEditVisible" title="编辑同步任务" width="540px" destroy-on-close>
      <el-form :model="syncForm" label-width="130px">
        <el-form-item label="Cron 表达式">
          <el-input v-model="syncForm.cron_expr" class="mono" placeholder="分 时 日 月 周，如 0 2 * * *" />
          <div class="text-secondary" style="font-size: 12px; line-height: 1.6">
            常用：0 2 * * *（每日 2 点）｜*/30 * * * *（每 30 分钟）｜0 3 * * 1（每周一 3 点）
          </div>
        </el-form-item>
        <el-form-item label="批量大小">
          <el-input-number v-model="syncForm.batch_size" :min="100" :max="100000" :step="1000" style="width: 100%" />
        </el-form-item>
        <el-form-item label="单次上限">
          <el-input-number v-model="syncForm.max_rows_per_run" :min="0" :max="10000000" :step="10000" style="width: 100%" />
          <div class="text-secondary" style="font-size: 12px">0 = 不限制</div>
        </el-form-item>
        <el-form-item label="重叠策略">
          <el-select v-model="syncForm.overlap_policy" style="width: 100%">
            <el-option label="跳过（上轮未完成则本轮不执行）" value="skip" />
            <el-option label="排队（等待上轮放锁，超过 DF_SYNC_QUEUE_WAIT 则本轮跳过）" value="queue" />
          </el-select>
          <div class="text-secondary" style="font-size: 12px">等待上限为服务端配置，超时同样记一条 skipped 批次</div>
        </el-form-item>
        <el-form-item label="优先级">
          <el-slider v-model="syncForm.priority" :min="1" :max="9" show-stops style="width: 100%" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="syncForm.enabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="syncEditVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingSync" @click="saveSync">保存</el-button>
      </template>
    </el-dialog>

    <!-- 消费任务编辑弹窗 -->
    <el-dialog v-model="consumeEditVisible" title="编辑消费任务" width="520px" destroy-on-close>
      <el-form :model="consumeForm" label-width="130px">
        <el-form-item label="Cron 表达式">
          <el-input v-model="consumeForm.cron_expr" class="mono" placeholder="分 时 日 月 周，如 30 2 * * *" />
        </el-form-item>
        <el-form-item label="依赖同步任务">
          <el-select v-model="consumeForm.depends_on_task_code" clearable placeholder="可选：依赖的同步任务编码" style="width: 100%">
            <el-option v-for="t in syncTasks" :key="t.task_code" :label="t.task_code" :value="t.task_code" />
          </el-select>
          <div class="text-secondary" style="font-size: 12px">
            设置后：仅当依赖同步任务当日成功，消费任务才会按计划执行
          </div>
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="consumeForm.enabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="consumeEditVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingConsume" @click="saveConsume">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import dayjs from 'dayjs'
import {
  listSyncTasks, updateSyncTask, runSyncNow, reloadScheduler,
  listConsumeTasks, updateConsumeTask, triggerConsumeTask,
  type SyncTask, type ConsumeTask, type SyncTaskPayload, type ConsumeTaskPayload,
  type ScheduleResult,
} from '@/api/tasks'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const activeTab = ref('sync')

const loadingSync = ref(false)
const loadingConsume = ref(false)
const reloading = ref(false)
const syncTasks = ref<SyncTask[]>([])
const consumeTasks = ref<ConsumeTask[]>([])

const syncEditVisible = ref(false)
const savingSync = ref(false)
const syncForm = reactive<SyncTaskPayload & { id: number }>({
  id: 0, cron_expr: '', enabled: 1, batch_size: 5000,
  max_rows_per_run: 0, overlap_policy: 'skip', priority: 5,
})

const consumeEditVisible = ref(false)
const savingConsume = ref(false)
const consumeForm = reactive<ConsumeTaskPayload & { id: number }>({
  id: 0, cron_expr: '', enabled: 1, depends_on_task_code: '',
})

function fmt(t: string | null | undefined): string {
  return t ? dayjs(t).format('MM-DD HH:mm') : '-'
}

const STATUS_NAMES: Record<string, string> = {
  queued: '排队中', running: '执行中', success: '成功',
  partial: '部分成功', failed: '失败', skipped: '已跳过',
}
const STATUS_TAGS: Record<string, string> = {
  queued: 'info', running: 'primary', success: 'success',
  partial: 'warning', failed: 'danger', skipped: 'warning',
}
function statusName(s: string) { return STATUS_NAMES[s] || s }
function batchStatusTag(s: string) { return STATUS_TAGS[s] || 'info' }

/**
 * DF-007：调度器重载回执带上 registered/failed。cron 非法的任务不会注册，
 * 只报"已更新"等于把没排上程的任务藏起来，所以失败清单必须显式提示。
 */
function reportSchedule(res: ScheduleResult, okText: string) {
  ElMessage.success(`${okText}，调度器已注册 ${res.registered} 个任务`)
  if (res.failed.length) {
    const bad = res.failed.map(f => f.task_code).join('、')
    ElMessage.warning(`${res.failed.length} 个任务 cron 非法、未排入调度：${bad}`)
  }
}

async function loadSync() {
  loadingSync.value = true
  try {
    syncTasks.value = (await listSyncTasks()).items
  } finally {
    loadingSync.value = false
  }
}

async function loadConsume() {
  loadingConsume.value = true
  try {
    consumeTasks.value = (await listConsumeTasks()).items
  } finally {
    loadingConsume.value = false
  }
}

function openSyncEdit(row: SyncTask) {
  Object.assign(syncForm, {
    id: row.id,
    cron_expr: row.cron_expr,
    enabled: row.enabled,
    batch_size: row.batch_size,
    max_rows_per_run: row.max_rows_per_run,
    overlap_policy: row.overlap_policy,
    priority: row.priority,
  })
  syncEditVisible.value = true
}

async function saveSync() {
  savingSync.value = true
  try {
    const { id, ...payload } = syncForm
    const res = await updateSyncTask(id, payload)
    reportSchedule(res, '同步任务已更新')
    syncEditVisible.value = false
    await loadSync()
  } finally {
    savingSync.value = false
  }
}

async function onToggleSync(row: SyncTask, v: boolean) {
  const res = await updateSyncTask(row.id, {
    cron_expr: row.cron_expr, enabled: v ? 1 : 0, batch_size: row.batch_size,
    max_rows_per_run: row.max_rows_per_run, overlap_policy: row.overlap_policy,
    priority: row.priority,
  })
  reportSchedule(res, v ? '任务已启用' : '任务已停用')
  await loadSync()
}

async function onRunNow(row: SyncTask) {
  const res = await runSyncNow(row.id)
  ElMessage.success(`已创建执行批次 #${res.batch_id}，请到运行监控查看`)
}

async function onReloadScheduler() {
  reloading.value = true
  try {
    const res = await reloadScheduler()
    reportSchedule(res, '调度器已重载')
    await loadSync()
  } finally {
    reloading.value = false
  }
}

function openConsumeEdit(row: ConsumeTask) {
  Object.assign(consumeForm, {
    id: row.id,
    cron_expr: row.cron_expr,
    enabled: row.enabled,
    depends_on_task_code: row.depends_on_task_code || '',
  })
  consumeEditVisible.value = true
}

async function saveConsume() {
  savingConsume.value = true
  try {
    const { id, ...payload } = consumeForm
    await updateConsumeTask(id, payload)
    ElMessage.success('消费任务已更新（各服务 30s 内热加载）')
    consumeEditVisible.value = false
    await loadConsume()
  } finally {
    savingConsume.value = false
  }
}

async function onToggleConsume(row: ConsumeTask, v: boolean) {
  await updateConsumeTask(row.id, {
    cron_expr: row.cron_expr, enabled: v ? 1 : 0,
    depends_on_task_code: row.depends_on_task_code || undefined,
  })
  ElMessage.success(v ? '任务已启用' : '任务已停用')
  await loadConsume()
}

async function onTriggerConsume(row: ConsumeTask) {
  await triggerConsumeTask(row.id)
  ElMessage.success(`已请求触发 ${row.task_code}，等待 ${row.consumer_service} 认领执行`)
  await loadConsume()
}

onMounted(() => { loadSync(); loadConsume() })
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
</style>
