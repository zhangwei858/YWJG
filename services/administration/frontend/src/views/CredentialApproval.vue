<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>审批工作台</h2>
      <el-button :icon="Back" @click="$router.push({ name: 'CredentialList' })">返回列表</el-button>
    </div>

    <el-tabs v-model="activeTab" @tab-change="loadData">
      <el-tab-pane :label="`待审批（${pendingCount}）`" name="pending">
        <el-table :data="pendingTasks" v-loading="loading" border stripe>
          <el-table-column prop="apply_no" label="申请单号" width="220" />
          <el-table-column label="医师" min-width="140">
            <template #default="{ row }">
              <div>{{ row.physician_name }}</div>
              <div class="text-muted text-sm">{{ row.physician_code }}</div>
            </template>
          </el-table-column>
          <el-table-column prop="dept_name" label="科室" width="120" />
          <el-table-column label="资质类型" min-width="160">
            <template #default="{ row }">
              <div>{{ row.type_name || row.credential_type }}</div>
              <div class="text-muted text-sm" v-if="row.scope">{{ row.scope }}</div>
            </template>
          </el-table-column>
          <el-table-column label="申请时间" width="160">
            <template #default="{ row }">{{ formatDate(row.apply_date) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openApproval(row)">审批</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="已审批" name="done">
        <el-form :inline="true" class="mb-md">
          <el-form-item label="状态">
            <el-select v-model="doneFilter" style="width: 140px" @change="loadDoneList">
              <el-option label="全部" value="" />
              <el-option label="审批通过" :value="1" />
              <el-option label="已拒绝" :value="4" />
              <el-option label="已撤销" :value="3" />
            </el-select>
          </el-form-item>
        </el-form>
        <el-table :data="doneList" v-loading="doneLoading" border stripe>
          <el-table-column prop="apply_no" label="申请单号" width="220" />
          <el-table-column label="医师" min-width="140">
            <template #default="{ row }">
              <div>{{ row.physician_name }}</div>
              <div class="text-muted text-sm">{{ row.physician_code }}</div>
            </template>
          </el-table-column>
          <el-table-column prop="dept_name" label="科室" width="120" />
          <el-table-column label="资质类型" min-width="140">
            <template #default="{ row }">{{ row.type_name || row.credential_type }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="审批意见" min-width="160">
            <template #default="{ row }">{{ row.approve_comment || '—' }}</template>
          </el-table-column>
          <el-table-column label="有效期" width="200">
            <template #default="{ row }">
              <span v-if="row.effective_date">{{ row.effective_date }} 至 {{ row.expiry_date }}</span>
              <span v-else class="text-muted">—</span>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <!-- 审批弹窗 -->
    <el-dialog v-model="dialogVisible" title="审批资质申请" width="520px">
      <el-descriptions v-if="currentTask" :column="2" border class="mb-md">
        <el-descriptions-item label="申请单号">{{ currentTask.apply_no }}</el-descriptions-item>
        <el-descriptions-item label="医师">{{ currentTask.physician_name }}</el-descriptions-item>
        <el-descriptions-item label="科室">{{ currentTask.dept_name }}</el-descriptions-item>
        <el-descriptions-item label="资质类型">{{ currentTask.type_name || currentTask.credential_type }}</el-descriptions-item>
        <el-descriptions-item label="授权范围" :span="2">{{ currentTask.scope || '—' }}</el-descriptions-item>
        <el-descriptions-item label="申请时间" :span="2">{{ formatDate(currentTask.apply_date) }}</el-descriptions-item>
      </el-descriptions>
      <el-form>
        <el-form-item label="审批意见" required>
          <el-input
            v-model="approvalForm.comment"
            type="textarea"
            :rows="3"
            placeholder="请输入审批意见"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="danger" :loading="saving" @click="handleApprove('reject')">拒绝</el-button>
        <el-button type="primary" :loading="saving" @click="handleApprove('approve')">通过</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Back } from '@element-plus/icons-vue'
import {
  myPendingTasks,
  listCredentials,
  listCredentialTypes,
  approveCredential,
  type PendingTask,
  type Credential,
  type CredentialType,
} from '@/api/credential'

const activeTab = ref('pending')
const loading = ref(false)
const doneLoading = ref(false)
const saving = ref(false)

const pendingTasks = ref<PendingTask[]>([])
const doneList = ref<Credential[]>([])
const credentialTypes = ref<CredentialType[]>([])
const pendingCount = ref(0)
const doneFilter = ref<number | ''>('')

const dialogVisible = ref(false)
const currentTask = ref<PendingTask | null>(null)
const approvalForm = reactive({ comment: '' })

async function loadData() {
  if (activeTab.value === 'pending') {
    loadPending()
  } else {
    loadDoneList()
  }
}

async function loadPending() {
  loading.value = true
  try {
    pendingTasks.value = await myPendingTasks()
    pendingCount.value = pendingTasks.value.length
  } finally {
    loading.value = false
  }
}

async function loadDoneList() {
  doneLoading.value = true
  try {
    const status = doneFilter.value === '' ? undefined : doneFilter.value
    const res = await listCredentials({
      page: 1,
      page_size: 50,
      status: status !== undefined ? status : undefined,
    })
    // 已审批 = 排除待审批(0) 的记录
    doneList.value = res.items.filter((c: Credential) => c.status !== 0)
  } finally {
    doneLoading.value = false
  }
}

function openApproval(row: PendingTask) {
  currentTask.value = row
  approvalForm.comment = ''
  dialogVisible.value = true
}

async function handleApprove(action: 'approve' | 'reject') {
  if (!currentTask.value) return
  if (!approvalForm.comment.trim()) {
    ElMessage.warning('请输入审批意见')
    return
  }
  saving.value = true
  try {
    await approveCredential({
      credential_id: currentTask.value.id,
      action,
      comment: approvalForm.comment,
    })
    ElMessage.success(action === 'approve' ? '审批通过' : '已拒绝')
    dialogVisible.value = false
    loadPending()
  } finally {
    saving.value = false
  }
}

function statusTagType(status: number): '' | 'success' | 'warning' | 'info' | 'danger' {
  switch (status) {
    case 0: return 'warning'
    case 1: return 'success'
    case 2: return 'info'
    case 3: return 'danger'
    case 4: return 'info'
    default: return ''
  }
}

function formatDate(s: string | null): string {
  if (!s) return '—'
  return s.replace('T', ' ').slice(0, 19)
}

onMounted(async () => {
  try {
    credentialTypes.value = await listCredentialTypes()
    await loadPending()
  } catch {
    // 请求类异常已由 request 拦截器统一弹出提示，此处静默避免双弹
  }
})
</script>

<style scoped>
.flex-between { display: flex; justify-content: space-between; align-items: center; }
.text-muted { color: #909399; }
.text-sm { font-size: 12px; }
.mb-md { margin-bottom: 16px; }
</style>
