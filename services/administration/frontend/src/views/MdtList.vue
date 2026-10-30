<template>
  <div class="mdt-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>MDT 管理</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="goApply">申请 MDT</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="待申请" :value="0" />
            <el-option label="待审批" :value="1" />
            <el-option label="已拒绝" :value="2" />
            <el-option label="已确认" :value="3" />
            <el-option label="已完成" :value="4" />
            <el-option label="已取消" :value="5" />
          </el-select>
        </el-form-item>
        <el-form-item label="申请科室">
          <el-select v-model="filter.apply_dept_id" placeholder="全部" clearable style="width: 160px">
            <el-option v-for="d in departments" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="标题/疾病类型" clearable style="width: 200px" @keyup.enter="onSearch" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="mdt_no" label="MDT 编号" width="160" />
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="disease_type" label="疾病类型" width="130" show-overflow-tooltip />
        <el-table-column prop="apply_dept_name" label="申请科室" width="120" />
        <el-table-column prop="applicant_name" label="申请人" width="100" />
        <el-table-column prop="planned_time" label="计划时间" width="170">
          <template #default="{ row }">
            <span v-if="row.planned_time">{{ formatTime(row.planned_time) }}</span>
            <span v-else class="text-muted">未设置</span>
          </template>
        </el-table-column>
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="申请时间" width="170" />
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button v-if="row.status === 1" size="small" type="primary" link @click="openApprove(row)">审批</el-button>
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
    <el-dialog v-model="detailVisible" title="MDT 详情" width="750px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="MDT 编号">{{ detail.mdt_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="标题" :span="2">{{ detail.title }}</el-descriptions-item>
        <el-descriptions-item label="疾病类型">{{ detail.disease_type || '-' }}</el-descriptions-item>
        <el-descriptions-item label="申请科室">{{ detail.apply_dept_name }}</el-descriptions-item>
        <el-descriptions-item label="申请人">{{ detail.applicant_name }}</el-descriptions-item>
        <el-descriptions-item label="计划时间">{{ detail.planned_time ? formatTime(detail.planned_time) : '-' }}</el-descriptions-item>
        <el-descriptions-item label="地点">{{ detail.location || '-' }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.conclusion" label="会诊结论" :span="2">{{ detail.conclusion }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.follow_up_plan" label="随访计划" :span="2">{{ detail.follow_up_plan }}</el-descriptions-item>
      </el-descriptions>

      <!-- 参与人员 -->
      <div class="member-section" v-if="detail && detail.members.length > 0">
        <h4>参与人员（{{ detail.members.length }}）</h4>
        <el-table :data="detail.members" stripe size="small">
          <el-table-column prop="physician_name" label="医师姓名" width="120" />
          <el-table-column prop="practitioner_no" label="执业编号" width="130" />
          <el-table-column prop="dept_name" label="所属科室" width="120" />
          <el-table-column prop="role" label="角色" width="100" />
          <el-table-column prop="opinions" label="意见" min-width="150" show-overflow-tooltip />
        </el-table>
      </div>

      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
        <el-button v-if="detail && detail.status === 1" type="primary" @click="openApprove(detail)">审批</el-button>
      </template>
    </el-dialog>

    <!-- 审批对话框 -->
    <el-dialog v-model="approveVisible" title="MDT 审批" width="480px">
      <el-form label-width="80px">
        <el-form-item label="MDT 编号">
          <span>{{ currentRow?.mdt_no }}</span>
        </el-form-item>
        <el-form-item label="标题">
          <span>{{ currentRow?.title }}</span>
        </el-form-item>
        <el-form-item label="审批结果">
          <el-radio-group v-model="approveForm.approved">
            <el-radio :value="true">通过</el-radio>
            <el-radio :value="false">拒绝</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="approveForm.comment" type="textarea" :rows="3" placeholder="请输入审批意见（选填）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="approveVisible = false">取消</el-button>
        <el-button type="primary" :loading="approving" @click="submitApprove">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { getMdtList, getMdt, approveMdt } from '@/api/mdt'
import { listDepartmentsFlat } from '@/api/department'

const router = useRouter()
const loading = ref(false)
const list = ref<any[]>([])
const total = ref(0)
const departments = ref<any[]>([])

const filter = reactive({
  page: 1,
  page_size: 10,
  status: null as number | null,
  apply_dept_id: null as number | null,
  keyword: '',
})

const detailVisible = ref(false)
const detail = ref<any>(null)
const approveVisible = ref(false)
const currentRow = ref<any>(null)
const approving = ref(false)
const approveForm = reactive({ approved: true, comment: '' })

const STATUS_TAG_MAP: Record<number, any> = {
  0: 'info',
  1: 'warning',
  2: 'danger',
  3: 'primary',
  4: 'success',
  5: 'info',
}

function statusTagType(status: number) {
  return STATUS_TAG_MAP[status] || 'info'
}

function formatTime(time: string) {
  if (!time) return ''
  return new Date(time).toLocaleString('zh-CN', { hour12: false })
}

async function loadDepartments() {
  try {
    const res = await listDepartmentsFlat()
    departments.value = Array.isArray(res) ? res : []
  } catch {
    // 忽略
  }
}

async function loadList() {
  loading.value = true
  try {
    const params: any = { page: filter.page, page_size: filter.page_size }
    if (filter.status !== null) params.status = filter.status
    if (filter.apply_dept_id !== null) params.apply_dept_id = filter.apply_dept_id
    if (filter.keyword) params.keyword = filter.keyword
    const res = await getMdtList(params)
    list.value = res.items || []
    total.value = res.total || 0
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
  filter.status = null
  filter.apply_dept_id = null
  filter.keyword = ''
  filter.page = 1
  loadList()
}

function goApply() {
  router.push({ name: 'MdtApply' })
}

async function viewDetail(id: number) {
  try {
    detail.value = await getMdt(id)
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

function openApprove(row: any) {
  currentRow.value = row
  approveForm.approved = true
  approveForm.comment = ''
  approveVisible.value = true
}

async function submitApprove() {
  if (!currentRow.value) return
  approving.value = true
  try {
    await approveMdt(currentRow.value.id, {
      approved: approveForm.approved,
      comment: approveForm.comment || undefined,
    })
    ElMessage.success('审批完成')
    approveVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '审批失败')
  } finally {
    approving.value = false
  }
}

onMounted(() => {
  loadDepartments()
  loadList()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filter-form {
  margin-bottom: 0;
}
.member-section {
  margin-top: 20px;
  border-top: 1px solid var(--el-border-color);
  padding-top: 16px;
}
.member-section h4 {
  margin: 0 0 12px;
  font-size: 14px;
  color: var(--el-text-color-primary);
}
.text-muted {
  color: var(--el-text-color-secondary);
}
.mt-4 {
  margin-top: 16px;
}
</style>
