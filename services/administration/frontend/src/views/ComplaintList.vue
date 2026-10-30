<template>
  <div class="complaint-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>医疗纠纷</span>
          <el-button :icon="Refresh" @click="loadList">刷新</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="待登记" :value="0" />
            <el-option label="处理中" :value="1" />
            <el-option label="已结案" :value="2" />
            <el-option label="已归档" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="filter.complaint_type" placeholder="全部" clearable style="width: 140px">
            <el-option label="服务态度" value="服务态度" />
            <el-option label="医疗质量" value="医疗质量" />
            <el-option label="医疗费用" value="医疗费用" />
            <el-option label="药品问题" value="药品问题" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="科室">
          <el-select v-model="filter.dept_id" placeholder="全部" clearable style="width: 140px" filterable>
            <el-option
              v-for="d in deptOptions"
              :key="d.id"
              :label="d.dept_name"
              :value="d.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="complaint_no" label="纠纷编号" width="170" />
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="complainant_name" label="投诉人" width="100" />
        <el-table-column prop="dept_name" label="涉及科室" width="120" />
        <el-table-column prop="physician_name" label="涉事医师" width="100" />
        <el-table-column prop="severity_name" label="严重级别" width="90">
          <template #default="{ row }">
            <el-tag :type="severityTagType(row.severity_level)" size="small">
              {{ row.severity_name }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status_name" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="goDetail(row.id)">详情</el-button>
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
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { getComplaints, type Complaint } from '@/api/complaint'
import { listDepartmentsFlat } from '@/api/department'

const router = useRouter()

const list = ref<Complaint[]>([])
const loading = ref(false)
const total = ref(0)
const deptOptions = ref<{ id: number; dept_name: string }[]>([])

const filter = reactive({
  page: 1,
  page_size: 10,
  status: undefined as number | undefined,
  complaint_type: '' as string | undefined,
  dept_id: undefined as number | undefined,
})

async function loadDepts() {
  try {
    const res: any = await listDepartmentsFlat()
    deptOptions.value = res || []
  } catch {
    // 科室列表加载失败不影响主流程
  }
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getComplaints({
      page: filter.page,
      page_size: filter.page_size,
      status: filter.status,
      complaint_type: filter.complaint_type,
      dept_id: filter.dept_id,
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
  filter.status = undefined
  filter.complaint_type = undefined
  filter.dept_id = undefined
  filter.page = 1
  loadList()
}

function goDetail(id: number) {
  router.push({ name: 'ComplaintDetail', params: { id } })
}

function statusTagType(status: number) {
  return ({ 0: 'warning', 1: 'primary', 2: 'success', 3: 'info' } as const)[status] || 'info'
}

function severityTagType(level: number) {
  return ({ 1: '', 2: 'warning', 3: 'danger' } as const)[level] || ''
}

onMounted(() => {
  loadDepts()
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
  margin-bottom: 12px;
}
.mt-4 {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
