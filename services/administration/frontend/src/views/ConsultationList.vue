<template>
  <div class="consultation-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>会诊管理</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="goApply">发起会诊</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="类型">
          <el-select v-model="filter.type" placeholder="全部" clearable style="width: 140px">
            <el-option label="院内会诊" value="internal" />
            <el-option label="院外会诊" value="external" />
            <el-option label="多学科会诊" value="multidisciplinary" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 140px">
            <el-option label="待审批" :value="0" />
            <el-option label="已同意" :value="1" />
            <el-option label="已拒绝" :value="2" />
            <el-option label="已完成" :value="3" />
            <el-option label="已取消" :value="4" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="consult_no" label="会诊编号" width="180" />
        <el-table-column prop="type_name" label="类型" width="120">
          <template #default="{ row }">
            <el-tag size="small">{{ row.type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="apply_dept_name" label="申请科室" width="120" />
        <el-table-column prop="applicant_name" label="申请人" width="100" />
        <el-table-column prop="target_dept_name" label="目标科室" width="120" />
        <el-table-column prop="target_physician_name" label="目标医师" width="100" />
        <el-table-column prop="consult_reason" label="会诊理由" min-width="200" show-overflow-tooltip />
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="申请时间" width="170" />
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button v-if="row.status === 0" size="small" type="primary" link @click="openApprove(row)">审批</el-button>
            <el-button v-if="row.status === 1" size="small" type="success" link @click="openComplete(row)">完成</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="mt-4"
        v-model:current-page="filter.page"
        v-model:page-size="filter.page_size"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadList"
        @current-change="loadList"
      />
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailVisible" title="会诊详情" width="700px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="会诊编号">{{ detail.consult_no }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ detail.type_name }}</el-descriptions-item>
        <el-descriptions-item label="申请科室">{{ detail.apply_dept_name }}</el-descriptions-item>
        <el-descriptions-item label="申请人">{{ detail.applicant_name }}</el-descriptions-item>
        <el-descriptions-item label="目标科室">{{ detail.target_dept_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="目标医师">{{ detail.target_physician_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="会诊类型">{{ detail.consult_type || '-' }}</el-descriptions-item>
        <el-descriptions-item label="要求时间">{{ detail.required_time || '-' }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="短信通知">{{ detail.sms_notified ? '已通知' : '未通知' }}</el-descriptions-item>
        <el-descriptions-item label="会诊理由" :span="2">{{ detail.consult_reason }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.approve_comment" label="审批意见" :span="2">{{ detail.approve_comment }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.consult_opinion" label="会诊意见" :span="2">{{ detail.consult_opinion }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <!-- 审批对话框 -->
    <el-dialog v-model="approveVisible" title="会诊审批" width="500px">
      <el-form label-width="80px">
        <el-form-item label="会诊编号">{{ currentRow?.consult_no }}</el-form-item>
        <el-form-item label="审批结果">
          <el-radio-group v-model="approveForm.approved">
            <el-radio :value="true">同意</el-radio>
            <el-radio :value="false">拒绝</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="approveForm.approve_comment" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="approveVisible = false">取消</el-button>
        <el-button type="primary" @click="submitApprove">确定</el-button>
      </template>
    </el-dialog>

    <!-- 完成对话框 -->
    <el-dialog v-model="completeVisible" title="完成会诊" width="500px">
      <el-form label-width="80px">
        <el-form-item label="会诊编号">{{ currentRow?.consult_no }}</el-form-item>
        <el-form-item label="会诊意见" required>
          <el-input v-model="completeForm.consult_opinion" type="textarea" :rows="4" placeholder="请填写会诊意见" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="completeVisible = false">取消</el-button>
        <el-button type="primary" @click="submitComplete">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import {
  getConsultations,
  getConsultation,
  approveConsultation,
  completeConsultation,
  type Consultation,
  type ConsultationDetail,
} from '@/api/consultation'

const router = useRouter()

const list = ref<Consultation[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  type: '',
  status: undefined as number | undefined,
})

const detailVisible = ref(false)
const detail = ref<ConsultationDetail | null>(null)

const approveVisible = ref(false)
const currentRow = ref<Consultation | null>(null)
const approveForm = reactive({ approved: true, approve_comment: '' })

const completeVisible = ref(false)
const completeForm = reactive({ consult_opinion: '' })

function statusTagType(status: number) {
  return ({ 0: 'warning', 1: 'primary', 2: 'danger', 3: 'success', 4: 'info' } as const)[status] || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getConsultations({
      page: filter.page,
      page_size: filter.page_size,
      type: filter.type || undefined,
      status: filter.status,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch() {
  filter.page = 1
  loadList()
}

function onReset() {
  filter.type = ''
  filter.status = undefined
  filter.page = 1
  loadList()
}

function goApply() {
  router.push({ name: 'ConsultationApply' })
}

async function viewDetail(id: number) {
  try {
    const res: any = await getConsultation(id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

function openApprove(row: Consultation) {
  currentRow.value = row
  approveForm.approved = true
  approveForm.approve_comment = ''
  approveVisible.value = true
}

async function submitApprove() {
  if (!currentRow.value) return
  try {
    await approveConsultation(currentRow.value.id, {
      approved: approveForm.approved,
      approve_comment: approveForm.approve_comment,
    })
    ElMessage.success('审批完成')
    approveVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '审批失败')
  }
}

function openComplete(row: Consultation) {
  currentRow.value = row
  completeForm.consult_opinion = ''
  completeVisible.value = true
}

async function submitComplete() {
  if (!currentRow.value) return
  if (!completeForm.consult_opinion.trim()) {
    ElMessage.warning('请填写会诊意见')
    return
  }
  try {
    await completeConsultation(currentRow.value.id, { consult_opinion: completeForm.consult_opinion })
    ElMessage.success('会诊已完成')
    completeVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '完成失败')
  }
}

onMounted(loadList)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 12px;
}
.mt-4 {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
