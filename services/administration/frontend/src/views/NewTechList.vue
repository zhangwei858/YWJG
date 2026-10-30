<template>
  <div class="new-tech-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>新技术准入</span>
          <el-button type="primary" :icon="Plus" @click="goApply">申请新技术</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部状态" clearable style="width: 160px">
            <el-option v-for="(v, k) in STATUS_OPTIONS" :key="k" :label="v.label" :value="Number(k)" />
          </el-select>
        </el-form-item>
        <el-form-item label="技术名称">
          <el-input v-model="filter.tech_name" placeholder="模糊搜索" clearable style="width: 180px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="apply_no" label="申请编号" width="170" />
        <el-table-column prop="tech_name" label="技术名称" min-width="160" show-overflow-tooltip />
        <el-table-column prop="tech_category" label="技术类别" width="120">
          <template #default="{ row }">
            <el-tag size="small" type="info">{{ row.tech_category || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="apply_dept_name" label="申请科室" width="130" />
        <el-table-column prop="applicant_name" label="申请人" width="100" />
        <el-table-column label="状态" width="130">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="申请时间" width="170" />
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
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
    <el-dialog v-model="detailVisible" title="新技术详情" width="700px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="申请编号">{{ detail.apply_no }}</el-descriptions-item>
        <el-descriptions-item label="技术名称">{{ detail.tech_name }}</el-descriptions-item>
        <el-descriptions-item label="技术类别">{{ detail.tech_category || '-' }}</el-descriptions-item>
        <el-descriptions-item label="申请科室">{{ detail.apply_dept_name }}</el-descriptions-item>
        <el-descriptions-item label="申请人">{{ detail.applicant_name }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(detail.status)" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="技术介绍" :span="2">{{ detail.application || '-' }}</el-descriptions-item>
        <el-descriptions-item label="文献参考" :span="2">{{ detail.literature_ref || '-' }}</el-descriptions-item>
        <el-descriptions-item label="风险评估" :span="2">{{ detail.risk_assessment || '-' }}</el-descriptions-item>
        <el-descriptions-item label="预期效益" :span="2">{{ detail.expected_benefit || '-' }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.approval_remark" label="审批备注" :span="2">{{ detail.approval_remark }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.approved_by_name" label="审批人">{{ detail.approved_by_name }}</el-descriptions-item>
        <el-descriptions-item v-if="detail.approved_at" label="审批时间">{{ detail.approved_at }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getNewTechs,
  getNewTech,
  STATUS_MAP,
  type NewTechItem,
  type NewTechDetail,
} from '@/api/newTech'

const router = useRouter()

const list = ref<NewTechItem[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  status: undefined as number | undefined,
  tech_name: '',
})

const STATUS_OPTIONS = Object.fromEntries(
  Object.entries(STATUS_MAP).map(([k, v]) => [k, v])
)

const detailVisible = ref(false)
const detail = ref<NewTechDetail | null>(null)

function statusType(status: number) {
  return STATUS_MAP[status]?.type || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getNewTechs({
      page: filter.page,
      page_size: filter.page_size,
      status: filter.status,
      tech_name: filter.tech_name || undefined,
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
  filter.tech_name = ''
  filter.page = 1
  loadList()
}

function goApply() {
  router.push({ name: 'NewTechApply' })
}

async function viewDetail(id: number) {
  try {
    const res: any = await getNewTech(id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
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
