<template>
  <div class="complaint-detail" v-loading="loading">
    <el-card shadow="never" v-if="detail">
      <template #header>
        <div class="card-header">
          <span>医疗纠纷详情</span>
          <el-button type="primary" link @click="router.back()">返回</el-button>
        </div>
      </template>

      <!-- 基本信息 -->
      <el-descriptions :column="2" border class="mb-4">
        <el-descriptions-item label="纠纷编号">{{ detail.complaint_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="标题">{{ detail.title }}</el-descriptions-item>
        <el-descriptions-item label="严重级别">
          <el-tag :type="severityTagType(detail.severity_level)" size="small">{{ detail.severity_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="类型">{{ detail.complaint_type || '-' }}</el-descriptions-item>
        <el-descriptions-item label="投诉人">{{ detail.complainant_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="涉及科室">{{ detail.dept_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="涉事医师">{{ detail.physician_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="处理人">{{ detail.handler_name || '未指定' }}</el-descriptions-item>
        <el-descriptions-item label="创建人">{{ detail.created_by_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="创建时间" :span="2">{{ detail.created_at || '-' }}</el-descriptions-item>
        <el-descriptions-item label="描述" :span="2">
          {{ detail.description || '暂无描述' }}
        </el-descriptions-item>
      </el-descriptions>

      <!-- 状态变更 -->
      <div class="action-bar">
        <span class="action-label">状态变更：</span>
        <el-select v-model="form.status" :disabled="detail.status === 3" style="width: 140px; margin-right: 8px">
          <el-option label="待登记" :value="0" />
          <el-option label="处理中" :value="1" />
          <el-option label="已结案" :value="2" />
          <el-option label="已归档" :value="3" />
        </el-select>
        <el-button type="primary" size="small" @click="submitUpdate">保存</el-button>
        <el-button type="success" size="small" @click="openTransferDialog">转办</el-button>
      </div>
    </el-card>

    <!-- 转办时间线 -->
    <el-card shadow="never" class="mt-4" v-if="detail && detail.transfers.length">
      <template #header>
        <span>转办记录</span>
      </template>
      <el-timeline>
        <el-timeline-item
          v-for="t in detail.transfers"
          :key="t.id"
          :timestamp="t.transferred_at || ''"
          placement="top"
        >
          <el-card shadow="never">
            <p class="transfer-text">
              由 <strong>{{ t.from_dept_name || '原科室' }}</strong>
              转至 <strong>{{ t.to_dept_name }}</strong>
              <span v-if="t.to_handler_name">（{{ t.to_handler_name }}）</span>
              &nbsp;— 操作人：{{ t.transferred_by_name }}
            </p>
            <p v-if="t.reason" class="transfer-reason">原因：{{ t.reason }}</p>
          </el-card>
        </el-timeline-item>
      </el-timeline>
    </el-card>

    <!-- 转办对话框 -->
    <el-dialog v-model="transferVisible" title="转办投诉" width="500px">
      <el-form label-width="90px" ref="transferFormRef" :model="transferForm" :rules="transferRules">
        <el-form-item label="目标科室" prop="to_dept_id">
          <el-select v-model="transferForm.to_dept_id" placeholder="请选择目标科室" style="width: 100%" filterable>
            <el-option
              v-for="d in deptOptions"
              :key="d.id"
              :label="d.dept_name"
              :value="d.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="接收人">
          <el-select v-model="transferForm.to_handler_id" placeholder="可选" clearable style="width: 100%" filterable>
            <el-option
              v-for="u in handlerOptions"
              :key="u.id"
              :label="u.real_name"
              :value="u.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="转办原因">
          <el-input v-model="transferForm.reason" type="textarea" :rows="3" placeholder="请输入转办原因" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="transferVisible = false">取消</el-button>
        <el-button type="primary" @click="submitTransfer">确定转办</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getComplaint,
  updateComplaint,
  transferComplaint,
  type ComplaintDetail,
} from '@/api/complaint'
import { listDepartmentsFlat } from '@/api/department'

const route = useRoute()
const router = useRouter()
const complaintId = Number(route.params.id)

const loading = ref(false)
const detail = ref<ComplaintDetail | null>(null)

const deptOptions = ref<{ id: number; dept_name: string }[]>([])
const handlerOptions = ref<{ id: number; real_name: string }[]>([])

const transferVisible = ref(false)
const transferFormRef = ref()
const transferForm = reactive({
  to_dept_id: undefined as number | undefined,
  to_handler_id: undefined as number | undefined,
  reason: '',
})
const transferRules = {
  to_dept_id: [{ required: true, message: '请选择目标科室', trigger: 'change' }],
}

// 状态变更表单（复用 detail 中的 status）
const form = reactive({ status: 0 })

async function loadDetail() {
  loading.value = true
  try {
    const res = await getComplaint(complaintId)
    detail.value = res as ComplaintDetail
    form.status = res.status
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  } finally {
    loading.value = false
  }
}

async function loadDepts() {
  try {
    const res: any = await listDepartmentsFlat()
    deptOptions.value = res || []
  } catch {
    // 忽略
  }
}

async function submitUpdate() {
  if (!detail.value) return
  try {
    await updateComplaint(complaintId, { status: form.status })
    ElMessage.success('状态已更新')
    await loadDetail()
  } catch (e: any) {
    ElMessage.error(e.message || '更新失败')
  }
}

function openTransferDialog() {
  transferForm.to_dept_id = undefined
  transferForm.to_handler_id = undefined
  transferForm.reason = ''
  transferVisible.value = true
}

async function submitTransfer() {
  if (!transferFormRef.value) return
  await transferFormRef.value.validate(async (valid: boolean) => {
    if (!valid) return
    try {
      await transferComplaint(complaintId, {
        to_dept_id: transferForm.to_dept_id!,
        to_handler_id: transferForm.to_handler_id,
        reason: transferForm.reason || null,
      })
      ElMessage.success('转办成功')
      transferVisible.value = false
      await loadDetail()
    } catch (e: any) {
      ElMessage.error(e.message || '转办失败')
    }
  })
}

function statusTagType(status: number) {
  return ({ 0: 'warning', 1: 'primary', 2: 'success', 3: 'info' } as const)[status] || 'info'
}

function severityTagType(level: number) {
  return ({ 1: '', 2: 'warning', 3: 'danger' } as const)[level] || ''
}

onMounted(() => {
  loadDepts()
  loadDetail()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.mb-4 {
  margin-bottom: 16px;
}
.mt-4 {
  margin-top: 16px;
}
.action-bar {
  display: flex;
  align-items: center;
  padding: 12px 0;
  border-top: 1px solid #ebeef5;
}
.action-label {
  font-size: 14px;
  color: #606266;
  margin-right: 8px;
}
.transfer-text {
  margin: 0 0 4px;
  font-size: 14px;
}
.transfer-reason {
  margin: 0;
  font-size: 12px;
  color: #909399;
}
</style>
