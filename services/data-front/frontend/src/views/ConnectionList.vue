<template>
  <div class="page-container">
    <el-card shadow="never" class="page-card">
      <template #header>
        <div class="flex-between">
          <span class="card-title">源库连接管理</span>
          <el-button type="primary" icon="Plus" @click="openCreate" v-if="auth.hasPerm('df:connection:write')">
            新建连接
          </el-button>
        </div>
      </template>

      <el-alert
        class="mb-md"
        type="info"
        :closable="false"
        show-icon
        title="密码使用 AES-256-GCM 加密存储，界面永不明文回显；更新时密码留空表示不修改。"
      />

      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="conn_name" label="连接名称" min-width="140" />
        <el-table-column prop="db_type" label="类型" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.db_type === 'oracle' ? 'warning' : 'primary'">
              {{ row.db_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="主机 / 端口" min-width="180">
          <template #default="{ row }">
            <span class="mono">{{ row.host }}:{{ row.port }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="service_name" label="服务名/库名" min-width="130" />
        <el-table-column prop="username" label="用户名" min-width="110" />
        <el-table-column label="连通性" min-width="200">
          <template #default="{ row }">
            <template v-if="row.last_test_ok === null">
              <el-tag size="small" type="info">未测试</el-tag>
            </template>
            <template v-else-if="row.last_test_ok === 1">
              <el-tag size="small" type="success">正常</el-tag>
              <span class="text-secondary" style="margin-left: 8px; font-size: 12px">
                {{ formatTime(row.last_test_at) }}
              </span>
            </template>
            <template v-else>
              <el-tooltip :content="row.last_test_msg || '连接失败'" placement="top">
                <el-tag size="small" type="danger">失败</el-tag>
              </el-tooltip>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 1 ? 'success' : 'info'">
              {{ row.status === 1 ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button link type="success" size="small" @click="onTest(row)">测试</el-button>
            <el-popconfirm title="确定删除该连接？（被视图引用时禁止删除）" @confirm="onDelete(row)">
              <template #reference>
                <el-button link type="danger" size="small">删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新建/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑连接' : '新建连接'"
      width="560px"
      destroy-on-close
    >
      <el-form :model="form" label-width="110px" ref="formRef" :rules="rules">
        <el-form-item label="连接名称" prop="conn_name">
          <el-input v-model="form.conn_name" placeholder="如：HIS 生产库" maxlength="100" />
        </el-form-item>
        <el-form-item label="数据库类型" prop="db_type">
          <el-select v-model="form.db_type" style="width: 100%">
            <el-option label="Oracle" value="oracle" />
            <el-option label="SQL Server" value="mssql" />
          </el-select>
        </el-form-item>
        <el-form-item label="主机" prop="host">
          <el-input v-model="form.host" placeholder="IP 或域名" />
        </el-form-item>
        <el-form-item label="端口" prop="port">
          <el-input-number v-model="form.port" :min="1" :max="65535" style="width: 100%" />
        </el-form-item>
        <el-form-item label="服务名/库名" prop="service_name">
          <el-input v-model="form.service_name" placeholder="Oracle 服务名 / MSSQL 库名" />
        </el-form-item>
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            :placeholder="form.id ? '留空表示不修改密码' : '必填'"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.status" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import dayjs from 'dayjs'
import {
  listConnections, createConnection, updateConnection, deleteConnection, testConnection,
  type SourceConnection, type ConnectionPayload,
} from '@/api/connections'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const loading = ref(false)
const saving = ref(false)
const rows = ref<SourceConnection[]>([])
const dialogVisible = ref(false)
const formRef = ref<FormInstance>()

const emptyForm = (): ConnectionPayload & { id?: number } => ({
  id: undefined,
  conn_name: '',
  db_type: 'oracle',
  host: '',
  port: 1521,
  service_name: '',
  username: '',
  password: '',
  status: 1,
})
const form = reactive(emptyForm())

const rules: FormRules = {
  conn_name: [{ required: true, message: '请输入连接名称', trigger: 'blur' }],
  host: [{ required: true, message: '请输入主机', trigger: 'blur' }],
  service_name: [{ required: true, message: '请输入服务名/库名', trigger: 'blur' }],
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
}

function formatTime(t: string | null): string {
  return t ? dayjs(t).format('MM-DD HH:mm') : ''
}

async function load() {
  loading.value = true
  try {
    rows.value = (await listConnections()).items
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, emptyForm())
  dialogVisible.value = true
}

function openEdit(row: SourceConnection) {
  Object.assign(form, emptyForm(), {
    id: row.id,
    conn_name: row.conn_name,
    db_type: row.db_type,
    host: row.host,
    port: row.port,
    service_name: row.service_name,
    username: row.username,
    password: '',
    status: row.status,
  })
  dialogVisible.value = true
}

async function onSave() {
  await formRef.value?.validate()
  saving.value = true
  try {
    const { id, password, ...rest } = form
    const payload: ConnectionPayload = { ...rest }
    if (password) payload.password = password
    if (id) {
      await updateConnection(id, payload)
      ElMessage.success('连接已更新')
    } else {
      await createConnection(payload)
      ElMessage.success('连接已创建')
    }
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function onTest(row: SourceConnection) {
  const res = await testConnection(row.id)
  if (res.ok) {
    ElMessage.success(`连接正常：${res.message}`)
  } else {
    // DF-030：message 已在后端脱敏（保留 ORA-/errno，抹掉主机端口库名账号），可原样展示
    ElMessage.error(`连接失败：${res.message}`)
  }
  await load()
}

async function onDelete(row: SourceConnection) {
  await deleteConnection(row.id)
  ElMessage.success(`连接「${row.conn_name}」已删除（软删，历史批次的连接指向仍可追溯）`)
  await load()
}

onMounted(load)
</script>

<style scoped>
.card-title {
  font-size: 15px;
  font-weight: 600;
}
</style>
