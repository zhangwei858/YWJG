<template>
  <div class="drg-anomalies">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>入组异常</span>
          <el-button size="small" @click="resetQuery">重置</el-button>
        </div>
      </template>

      <!-- 筛选区 -->
      <el-form :model="filters" inline class="filter-form">
        <el-form-item label="异常类型">
          <el-select v-model="filters.anomaly_type" placeholder="全部" clearable style="width:140px">
            <el-option v-for="(name, code) in ANOMALY_TYPE_MAP" :key="code" :label="name" :value="code" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width:120px">
            <el-option v-for="(name, key) in ANOMALY_STATUS_MAP" :key="key" :label="name" :value="Number(key)" />
          </el-select>
        </el-form-item>
        <el-form-item label="DRG分组">
          <el-input v-model="filters.drg_group" placeholder="输入编码" clearable style="width:160px" @keyup.enter="loadData" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">查询</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 列表 -->
    <el-card shadow="never" class="mt-md">
      <template #header>
        <div class="card-header">
          <span>异常列表</span>
          <span class="text-secondary">共 {{ total }} 条</span>
        </div>
      </template>
      <el-table :data="tableData" stripe v-loading="loading" size="small">
        <el-table-column prop="patient_no" label="病例ID" width="100" />
        <el-table-column prop="drg_code" label="DRG分组" width="120">
          <template #default="{ row }">
            <span class="mono">{{ row.drg_code }}</span>
            <div class="text-secondary" style="font-size:11px">{{ row.drg_name }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="anomaly_type_name" label="异常类型" width="120">
          <template #default="{ row }">
            <el-tag :type="anomalyTypeTag(row.anomaly_type)" size="small">{{ row.anomaly_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="severity" label="严重程度" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="severityTag(row.severity)" size="small">{{ severityLabel(row.severity) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status_name" label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTag(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="dept_name" label="科室" width="100" show-overflow-tooltip />
        <el-table-column prop="diagnosis_name" label="诊断名称" min-width="140" show-overflow-tooltip />
        <el-table-column prop="created_at" label="创建时间" width="160" />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goDetail(row.id)">详情</el-button>
            <el-button link type="warning" size="small" @click="showHandleDialog(row)" :disabled="row.status === 2 || row.status === 3">处理</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        class="mt-3"
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        small
        layout="total, prev, pager, next"
        @current-change="loadData"
      />
    </el-card>

    <!-- 处理对话框 -->
    <el-dialog v-model="handleDialogVisible" title="处理异常" width="440px" destroy-on-close>
      <el-form :model="handleForm" label-width="90px">
        <el-form-item label="异常类型">
          <el-tag>{{ currentAnomaly?.anomaly_type_name }}</el-tag>
        </el-form-item>
        <el-form-item label="处理状态" prop="status">
          <el-radio-group v-model="handleForm.status">
            <el-radio :value="1">处理中</el-radio>
            <el-radio :value="2">已解决</el-radio>
            <el-radio :value="3">已关闭</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="处理备注">
          <el-input v-model="handleForm.handle_remark" type="textarea" :rows="3" placeholder="请输入处理说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="handleDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitHandle" :loading="submitting">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getAnomalies,
  handleAnomaly,
  ANOMALY_TYPE_MAP,
  ANOMALY_STATUS_MAP,
  type Anomaly,
} from '@/api/anomaly'

const router = useRouter()

const loading = ref(false)
const tableData = ref<Anomaly[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)

const filters = reactive({
  anomaly_type: '' as string | undefined,
  status: undefined as number | undefined,
  drg_group: '' as string | undefined,
})

// 处理对话框
const handleDialogVisible = ref(false)
const submitting = ref(false)
const currentAnomaly = ref<Anomaly | null>(null)
const handleForm = reactive({ status: 1, handle_remark: '' })

function anomalyTypeTag(type: string): string {
  const map: Record<string, string> = {
    misgroup: 'danger', high_cost: 'warning', long_stay: 'info',
    low_weight: '', death: 'danger', complication: 'warning',
  }
  return map[type] || ''
}

function severityTag(sev: number): string {
  if (sev >= 3) return 'danger'
  if (sev >= 2) return 'warning'
  return 'info'
}

function severityLabel(sev: number): string {
  return ['低', '中', '高'][sev - 1] || String(sev)
}

function statusTag(s: number): string {
  const map: Record<number, string> = { 0: 'danger', 1: 'warning', 2: 'success', 3: 'info' }
  return map[s] || ''
}

async function loadData() {
  loading.value = true
  try {
    const res: any = await getAnomalies({
      page: page.value,
      page_size: pageSize.value,
      anomaly_type: filters.anomaly_type,
      status: filters.status,
      drg_group: filters.drg_group,
    })
    tableData.value = res?.items || []
    total.value = res?.total || 0
  } catch {
    // API 暂无数据时静默
    tableData.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function resetQuery() {
  filters.anomaly_type = undefined
  filters.status = undefined
  filters.drg_group = ''
  page.value = 1
  loadData()
}

function goDetail(id: number) {
  router.push({ name: 'DrgCaseDetail', params: { id } })
}

function showHandleDialog(row: Anomaly) {
  currentAnomaly.value = row
  handleForm.status = row.status === 1 ? 1 : 2
  handleForm.handle_remark = ''
  handleDialogVisible.value = true
}

async function submitHandle() {
  if (!currentAnomaly.value) return
  submitting.value = true
  try {
    await handleAnomaly(currentAnomaly.value.id, {
      status: handleForm.status,
      handle_remark: handleForm.handle_remark || undefined,
    })
    ElMessage.success('处理成功')
    handleDialogVisible.value = false
    loadData()
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.text-secondary {
  color: var(--text-secondary);
  font-size: 12px;
}
.mono {
  font-family: 'Courier New', monospace;
  font-weight: 600;
}
</style>
