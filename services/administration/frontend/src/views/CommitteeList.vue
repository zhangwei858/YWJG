<template>
  <div class="committee-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>委员会管理</span>
          <el-button type="primary" :icon="Plus" @click="openCreate">新建委员会</el-button>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="类型">
          <el-select v-model="filter.committee_type" placeholder="全部类型" clearable style="width: 140px">
            <el-option label="学术" value="学术" />
            <el-option label="伦理" value="伦理" />
            <el-option label="药事" value="药事" />
            <el-option label="医疗质量" value="医疗质量" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="名称/编号" clearable style="width: 180px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="committee_code" label="委员会编号" width="140" />
        <el-table-column prop="committee_name" label="委员会名称" min-width="180" />
        <el-table-column prop="committee_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" type="info">{{ row.committee_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="chair_name" label="主任委员" width="100" />
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewMeetings(row.id, row.committee_name)">会议记录</el-button>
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

    <!-- 创建对话框 -->
    <el-dialog v-model="createVisible" title="新建委员会" width="560px">
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="110px">
        <el-form-item label="委员会编号" prop="committee_code">
          <el-input v-model="createForm.committee_code" placeholder="唯一编号" maxlength="32" />
        </el-form-item>
        <el-form-item label="委员会名称" prop="committee_name">
          <el-input v-model="createForm.committee_name" placeholder="如：医疗质量管理委员会" maxlength="128" />
        </el-form-item>
        <el-form-item label="委员会类型" prop="committee_type">
          <el-select v-model="createForm.committee_type" placeholder="请选择" style="width: 100%">
            <el-option label="学术" value="学术" />
            <el-option label="伦理" value="伦理" />
            <el-option label="药事" value="药事" />
            <el-option label="医疗质量" value="医疗质量" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="主任委员">
          <el-select v-model="createForm.chair_id" placeholder="请选择（可选）" clearable style="width: 100%">
            <el-option v-for="p in physicians" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="会议周期">
          <el-select v-model="createForm.meeting_cycle" style="width: 100%">
            <el-option label="每月" value="monthly" />
            <el-option label="每季度" value="quarterly" />
            <el-option label="每年" value="annual" />
          </el-select>
        </el-form-item>
        <el-form-item label="法定人数">
          <el-input-number v-model="createForm.quorum_count" :min="1" :max="50" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="createForm.description" type="textarea" :rows="3" placeholder="可选" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="onCreate">确定</el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailVisible" title="委员会详情" width="600px">
      <el-descriptions :column="2" border v-if="detail">
        <el-descriptions-item label="委员会编号">{{ detail.committee_code }}</el-descriptions-item>
        <el-descriptions-item label="委员会名称">{{ detail.committee_name }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ detail.committee_type }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="detail.status === 1 ? 'success' : 'danger'" size="small">{{ detail.status_name }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="主任委员">{{ detail.chair_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="会议周期">{{ detail.meeting_cycle }}</el-descriptions-item>
        <el-descriptions-item label="法定人数">{{ detail.quorum_count }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ detail.created_at }}</el-descriptions-item>
        <el-descriptions-item label="描述" :span="2">{{ detail.description || '-' }}</el-descriptions-item>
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
  getCommittees,
  createCommittee,
  getCommittee,
  type CommitteeItem,
  type CommitteeDetail,
  type CommitteeCreateData,
} from '@/api/committee'

const router = useRouter()

const list = ref<CommitteeItem[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  committee_type: '',
  keyword: '',
})

const detailVisible = ref(false)
const detail = ref<CommitteeDetail | null>(null)

const createVisible = ref(false)
const creating = ref(false)
const createFormRef = ref()
const createForm = reactive<CommitteeCreateData>({
  committee_code: '',
  committee_name: '',
  committee_type: '学术',
  description: '',
  chair_id: undefined,
  meeting_cycle: 'quarterly',
  quorum_count: 3,
})
const createRules = {
  committee_code: [{ required: true, message: '请输入委员会编号', trigger: 'blur' }],
  committee_name: [{ required: true, message: '请输入委员会名称', trigger: 'blur' }],
}

const physicians = ref<{ id: number; name: string }[]>([])

async function loadList() {
  loading.value = true
  try {
    const res: any = await getCommittees({
      page: filter.page,
      page_size: filter.page_size,
      committee_type: filter.committee_type || undefined,
      keyword: filter.keyword || undefined,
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
  filter.committee_type = ''
  filter.keyword = ''
  filter.page = 1
  loadList()
}

function openCreate() {
  createForm.committee_code = ''
  createForm.committee_name = ''
  createForm.committee_type = '学术'
  createForm.description = ''
  createForm.chair_id = undefined
  createForm.meeting_cycle = 'quarterly'
  createForm.quorum_count = 3
  createVisible.value = true
}

async function onCreate() {
  try {
    await createFormRef.value.validate()
  } catch {
    return
  }
  creating.value = true
  try {
    await createCommittee(createForm)
    ElMessage.success('委员会创建成功')
    createVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    creating.value = false
  }
}

async function viewDetail(id: number) {
  try {
    const res: any = await getCommittee(id)
    detail.value = res
    detailVisible.value = true
  } catch (e: any) {
    ElMessage.error(e.message || '加载详情失败')
  }
}

function viewMeetings(id: number, name: string) {
  document.title = name
  router.push(`/committees/${id}/meetings`)
}

async function loadPhysicians() {
  try {
    const res: any = await (await fetch(`${(import.meta as any).env?.VITE_API_BASE || '/api/v1/admin'}/physicians?page=1&page_size=500`)).json()
    physicians.value = (res?.items || []).map((p: any) => ({ id: p.id, name: p.name }))
  } catch {
    // 静默失败
  }
}

onMounted(() => {
  loadList()
  loadPhysicians()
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
