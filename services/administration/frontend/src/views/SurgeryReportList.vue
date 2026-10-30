<template>
  <div class="surgery-report-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>重大手术报告</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="goApply">提交报告</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="级别">
          <el-select v-model="filter.surgery_level" placeholder="全部" clearable style="width: 120px">
            <el-option label="一级" :value="1" />
            <el-option label="二级" :value="2" />
            <el-option label="三级" :value="3" />
            <el-option label="四级" :value="4" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 140px">
            <el-option label="待审批" :value="0" />
            <el-option label="已批准" :value="1" />
            <el-option label="已拒绝" :value="2" />
            <el-option label="已归档" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="report_no" label="报告编号" width="180" />
        <el-table-column prop="physician_name" label="主刀医师" width="100" />
        <el-table-column prop="dept_name" label="科室" width="120" />
        <el-table-column prop="surgery_name" label="手术名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="surgery_level_name" label="级别" width="80">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.surgery_level)" size="small">{{ row.surgery_level_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="surgery_date" label="手术日期" width="120" />
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="approved_at" label="审批时间" width="170" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button v-if="row.status === 0" size="small" type="primary" link @click="openApprove(row)">审批</el-button>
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
    <el-dialog v-model="detailVisible" title="手术报告详情" width="720px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="报告编号">{{ detail.report_no }}</el-descriptions-item>
        <el-descriptions-item label="主刀医师">{{ detail.physician_name }}</el-descriptions-item>
        <el-descriptions-item label="科室">{{ detail.dept_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="手术级别">{{ detail.surgery_level_name }}</el-descriptions-item>
        <el-descriptions-item label="手术名称" :span="2">{{ detail.surgery_name }}</el-descriptions-item>
        <el-descriptions-item label="手术日期">{{ detail.surgery_date }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="麻醉医师">{{ detail.anesthesiologist_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="审批人">{{ detail.approver_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="审批时间">{{ detail.approved_at || '-' }}</el-descriptions-item>
        <el-descriptions-item label="助手">{{ detail.assistant_ids?.length ? detail.assistant_ids.join(', ') : '-' }}</el-descriptions-item>
        <el-descriptions-item label="报告理由" :span="2">{{ detail.report_reason || '-' }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.approve_comment" label="审批意见" :span="2">{{ detail.approve_comment }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <!-- 审批对话框 -->
    <el-dialog v-model="approveVisible" title="手术报告审批" width="500px">
      <el-form label-width="80px">
        <el-form-item label="报告编号">{{ currentRow?.report_no }}</el-form-item>
        <el-form-item label="手术">{{ currentRow?.surgery_name }}</el-form-item>
        <el-form-item label="审批结果">
          <el-radio-group v-model="approveForm.approved">
            <el-radio :value="true">批准</el-radio>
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
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import {
  getSurgeryReports,
  getSurgeryReport,
  approveSurgeryReport,
  type SurgeryReport,
  type SurgeryReportDetail,
} from '@/api/surgery'

const router = useRouter()
const list = ref<SurgeryReport[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  surgery_level: undefined as number | undefined,
  status: undefined as number | undefined,
})

const detailVisible = ref(false)
const detail = ref<SurgeryReportDetail | null>(null)

const approveVisible = ref(false)
const currentRow = ref<SurgeryReport | null>(null)
const approveForm = reactive({ approved: true, approve_comment: '' })

function levelTagType(level: number) {
  return ({ 1: 'info', 2: '', 3: 'warning', 4: 'danger' } as const)[level] || 'info'
}
function statusTagType(status: number) {
  return ({ 0: 'warning', 1: 'success', 2: 'danger', 3: 'info' } as const)[status] || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getSurgeryReports({
      page: filter.page,
      page_size: filter.page_size,
      surgery_level: filter.surgery_level,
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
  filter.surgery_level = undefined
  filter.status = undefined
  filter.page = 1
  loadList()
}

function goApply() {
  router.push({ name: 'SurgeryReportApply' })
}

async function viewDetail(id: number) {
  try {
    const res: any = await getSurgeryReport(id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

function openApprove(row: SurgeryReport) {
  currentRow.value = row
  approveForm.approved = true
  approveForm.approve_comment = ''
  approveVisible.value = true
}

async function submitApprove() {
  if (!currentRow.value) return
  try {
    await approveSurgeryReport(currentRow.value.id, {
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
