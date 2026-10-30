<template>
  <div class="audit-logs">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>操作日志</span>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="用户">
          <el-input v-model="filter.user_name" placeholder="用户名" clearable style="width: 120px" />
        </el-form-item>
        <el-form-item label="模块">
          <el-select v-model="filter.module" placeholder="全部" clearable style="width: 140px">
            <el-option label="用户管理" value="sys_user" />
            <el-option label="资质授权" value="credential" />
            <el-option label="督导检查" value="supervision_plan" />
            <el-option label="不良事件" value="incident_report" />
            <el-option label="会诊管理" value="consultation" />
            <el-option label="重大手术" value="surgery_report" />
            <el-option label="排班管理" value="schedule" />
            <el-option label="通知公告" value="notice" />
            <el-option label="制度文档" value="policy_doc" />
            <el-option label="字典管理" value="dict_item" />
            <el-option label="系统配置" value="sys_config" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间">
          <el-date-picker v-model="filter.date_range" type="daterange" range-separator="至"
            start-placeholder="开始" end-placeholder="结束" size="small" style="width: 240px"
            value-format="YYYY-MM-DD" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadLogs">查询</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="logs" stripe v-loading="loading" size="small">
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">
            {{ row.created_at?.slice(0, 16) }}
          </template>
        </el-table-column>
        <el-table-column prop="user_name" label="用户" width="100" />
        <el-table-column prop="user_role" label="角色" width="80" />
        <el-table-column prop="module" label="模块" width="100" />
        <el-table-column prop="action" label="操作" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="actionTagType(row.action)">{{ row.action }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="target_type" label="对象" width="100">
          <template #default="{ row }">
            {{ row.target_type }} #{{ row.target_id }}
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="IP" width="120" />
        <el-table-column prop="user_agent" label="浏览器" min-width="140" show-overflow-tooltip />
      </el-table>

      <el-pagination
        class="mt-3"
        v-model:current-page="filter.page"
        v-model:page-size="filter.page_size"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadLogs"
        @current-change="loadLogs"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getAuditLogs, type AuditLog, type AuditLogParams } from '@/api/audit'

const logs = ref<AuditLog[]>([])
const total = ref(0)
const loading = ref(false)

const filter = ref({
  page: 1,
  page_size: 20,
  user_name: '',
  module: '',
  date_range: null as [string, string] | null,
})

function actionTagType(action: string) {
  // 后端 action 为大写枚举（CREATE/UPDATE/DELETE/LOGIN/LOGIN_FAIL/GRANT/REVOKE），
  // 键对齐大写并做 toUpperCase 兜底，避免恒走默认色
  const map: Record<string, string> = {
    CREATE: 'success',
    UPDATE: 'warning',
    DELETE: 'danger',
    GRANT: 'success',
    REVOKE: 'warning',
    LOGIN: 'info',
    LOGIN_FAIL: 'danger',
  }
  return map[(action || '').toUpperCase()] || ''
}

async function loadLogs() {
  loading.value = true
  try {
    const params: AuditLogParams = { page: filter.value.page, page_size: filter.value.page_size }
    if (filter.value.user_name) params.user_name = filter.value.user_name
    if (filter.value.module) params.module = filter.value.module
    if (filter.value.date_range) {
      params.start_date = filter.value.date_range[0]
      params.end_date = filter.value.date_range[1]
    }
    const res = await getAuditLogs(params)
    logs.value = res?.items || []
    total.value = res?.total || 0
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 16px;
}
</style>
