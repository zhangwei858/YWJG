<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>资质授权列表</h2>
      <div class="flex gap-sm">
        <el-button
          v-if="auth.hasPerm('credential:apply')"
          type="primary"
          :icon="Plus"
          @click="$router.push({ name: 'CredentialApply' })"
        >资质申请</el-button>
        <el-button :icon="Bell" @click="$router.push({ name: 'CredentialExpiry' })">到期预警</el-button>
        <el-button
          v-if="auth.hasPerm('credential:approve')"
          :icon="Check"
          @click="$router.push({ name: 'CredentialApproval' })"
        >审批工作台</el-button>
      </div>
    </div>

    <!-- 筛选区 -->
    <el-form :inline="true" :model="query" class="mb-md">
      <el-form-item label="关键字">
        <el-input
          v-model="query.keyword"
          placeholder="医师姓名/工号/申请单号"
          clearable
          style="width: 220px"
          @keyup.enter="handleSearch"
        />
      </el-form-item>
      <el-form-item label="资质类型">
        <el-select v-model="query.credential_type" placeholder="全部" clearable style="width: 180px">
          <el-option
            v-for="t in credentialTypes"
            :key="t.type_code"
            :label="t.type_name"
            :value="t.type_code"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="query.status" placeholder="全部" clearable style="width: 120px">
          <el-option label="待审批" :value="0" />
          <el-option label="有效" :value="1" />
          <el-option label="已过期" :value="2" />
          <el-option label="已撤销" :value="3" />
          <el-option label="已拒绝" :value="4" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button @click="handleReset">重置</el-button>
      </el-form-item>
    </el-form>

    <!-- 列表 -->
    <el-table :data="tableData" v-loading="loading" border stripe>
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
          <div>{{ typeName(row.credential_type) }}</div>
          <div class="text-muted text-sm" v-if="row.scope">{{ row.scope }}</div>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="有效期" width="200">
        <template #default="{ row }">
          <template v-if="row.effective_date">
            <div>{{ row.effective_date }} 至</div>
            <div>{{ row.expiry_date }}</div>
          </template>
          <span v-else class="text-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column prop="apply_date" label="申请时间" width="160">
        <template #default="{ row }">
          {{ formatDate(row.apply_date) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="auth.hasPerm('credential:revoke') && row.status === 1"
            link
            type="danger"
            size="small"
            @click="handleRevoke(row)"
          >撤销</el-button>
          <el-button link type="primary" size="small" @click="handleDetail(row)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="flex-end mt-md">
      <el-pagination
        v-model:current-page="query.page"
        v-model:page-size="query.page_size"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadData"
        @current-change="loadData"
      />
    </div>

    <!-- 详情弹窗 -->
    <el-dialog v-model="detailVisible" title="资质详情" width="600px">
      <el-descriptions v-if="current" :column="2" border>
        <el-descriptions-item label="申请单号">{{ current.apply_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(current.status)" size="small">{{ current.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="医师">{{ current.physician_name }}</el-descriptions-item>
        <el-descriptions-item label="工号">{{ current.physician_code }}</el-descriptions-item>
        <el-descriptions-item label="科室">{{ current.dept_name }}</el-descriptions-item>
        <el-descriptions-item label="资质类型">{{ typeName(current.credential_type) }}</el-descriptions-item>
        <el-descriptions-item label="授权范围" :span="2">{{ current.scope || '—' }}</el-descriptions-item>
        <el-descriptions-item label="生效日期">{{ current.effective_date || '—' }}</el-descriptions-item>
        <el-descriptions-item label="到期日期">{{ current.expiry_date || '—' }}</el-descriptions-item>
        <el-descriptions-item label="申请时间">{{ formatDate(current.apply_date) }}</el-descriptions-item>
        <el-descriptions-item label="审批时间">{{ formatDate(current.approved_at) }}</el-descriptions-item>
        <el-descriptions-item label="审批意见" :span="2">{{ current.approve_comment || '—' }}</el-descriptions-item>
        <el-descriptions-item v-if="current.revoked_reason" label="撤销原因" :span="2">
          {{ current.revoked_reason }}（{{ formatDate(current.revoked_at) }}）
        </el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <!-- 撤销弹窗 -->
    <el-dialog v-model="revokeVisible" title="撤销资质" width="450px">
      <el-form :model="revokeForm">
        <el-form-item label="撤销原因" required>
          <el-input v-model="revokeForm.reason" type="textarea" :rows="3" placeholder="请输入撤销原因" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="revokeVisible = false">取消</el-button>
        <el-button type="danger" :loading="saving" @click="confirmRevoke">确认撤销</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Bell, Check, Search } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import {
  listCredentials,
  listCredentialTypes,
  revokeCredential,
  type Credential,
  type CredentialType,
} from '@/api/credential'

const auth = useAuthStore()

const loading = ref(false)
const tableData = ref<Credential[]>([])
const total = ref(0)
const credentialTypes = ref<CredentialType[]>([])

const query = reactive({
  page: 1,
  page_size: 10,
  keyword: '',
  credential_type: '',
  status: undefined as number | undefined,
})

// 详情
const detailVisible = ref(false)
const current = ref<Credential | null>(null)

// 撤销
const revokeVisible = ref(false)
const saving = ref(false)
const revokeForm = reactive({ id: 0, reason: '' })

async function loadData() {
  loading.value = true
  try {
    const res = await listCredentials({
      page: query.page,
      page_size: query.page_size,
      keyword: query.keyword || undefined,
      credential_type: query.credential_type || undefined,
      status: query.status,
    })
    tableData.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

async function loadTypes() {
  credentialTypes.value = await listCredentialTypes()
}

function typeName(code: string): string {
  return credentialTypes.value.find((t) => t.type_code === code)?.type_name || code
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

function handleSearch() {
  query.page = 1
  loadData()
}

function handleReset() {
  query.keyword = ''
  query.credential_type = ''
  query.status = undefined
  query.page = 1
  loadData()
}

function handleDetail(row: Credential) {
  current.value = row
  detailVisible.value = true
}

function handleRevoke(row: Credential) {
  revokeForm.id = row.id
  revokeForm.reason = ''
  revokeVisible.value = true
}

async function confirmRevoke() {
  if (!revokeForm.reason.trim()) {
    ElMessage.warning('请输入撤销原因')
    return
  }
  saving.value = true
  try {
    await revokeCredential(revokeForm.id, revokeForm.reason)
    ElMessage.success('资质已撤销')
    revokeVisible.value = false
    loadData()
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadTypes()
  loadData()
})
</script>

<style scoped>
.text-muted { color: #909399; }
.text-sm { font-size: 12px; }
.flex-end { display: flex; justify-content: flex-end; }
.gap-sm { display: flex; gap: 8px; }
</style>
