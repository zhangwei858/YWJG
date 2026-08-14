<template>
  <div class="committee-meetings">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>{{ committeeName }} — 会议记录</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="openCreate">新建会议</el-button>
            <el-button @click="goBack">返回列表</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="类型">
          <el-select v-model="filter.meeting_type" placeholder="全部类型" clearable style="width: 120px">
            <el-option label="定期" value="regular" />
            <el-option label="临时" value="special" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="会议标题" clearable style="width: 180px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="meeting_no" label="会议编号" width="150" />
        <el-table-column prop="title" label="会议标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="meeting_date" label="会议日期" width="120" />
        <el-table-column prop="meeting_type_name" label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small">{{ row.meeting_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="location" label="地点" width="120" />
        <el-table-column prop="agenda" label="议程" min-width="160" show-overflow-tooltip />
        <el-table-column prop="decisions" label="决议" min-width="160" show-overflow-tooltip />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="meetingStatusType(row.meeting_status)" size="small">{{ row.meeting_status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="creator_name" label="创建人" width="100" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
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

    <!-- 新建会议对话框 -->
    <el-dialog v-model="createVisible" title="新建会议记录" width="680px">
      <el-form ref="createFormRef" :model="createForm" :rules="createRules" label-width="100px">
        <el-form-item label="会议标题" prop="title">
          <el-input v-model="createForm.title" placeholder="请输入会议标题" maxlength="256" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="会议日期" prop="meeting_date">
              <el-date-picker
                v-model="createForm.meeting_date"
                type="date"
                placeholder="选择日期"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="会议类型">
              <el-select v-model="createForm.meeting_type" style="width: 100%">
                <el-option label="定期" value="regular" />
                <el-option label="临时" value="special" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="会议地点">
          <el-input v-model="createForm.location" placeholder="如：行政楼三楼会议室" maxlength="256" />
        </el-form-item>
        <el-form-item label="议程">
          <el-input v-model="createForm.agenda" type="textarea" :rows="3" placeholder="会议议程内容" />
        </el-form-item>
        <el-form-item label="会议纪要">
          <el-input v-model="createForm.minutes" type="textarea" :rows="3" placeholder="会议记录要点" />
        </el-form-item>
        <el-form-item label="决议事项">
          <el-input v-model="createForm.decisions" type="textarea" :rows="2" placeholder="会议决议结果" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="onCreate">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  getMeetings,
  createMeeting,
  MEETING_STATUS_MAP,
  MEETING_TYPE_MAP,
  type MeetingItem,
  type MeetingCreateData,
} from '@/api/committee'

const route = useRoute()
const router = useRouter()
const committeeId = Number(route.params.id)
const committeeName = ref('')

const list = ref<MeetingItem[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1,
  page_size: 10,
  meeting_type: '',
  keyword: '',
})

const createVisible = ref(false)
const creating = ref(false)
const createFormRef = ref()
const createForm = reactive<MeetingCreateData>({
  meeting_no: '',
  title: '',
  meeting_date: '',
  meeting_type: 'regular',
  location: '',
  agenda: '',
  minutes: '',
  decisions: '',
})
const createRules = {
  title: [{ required: true, message: '请输入会议标题', trigger: 'blur' }],
  meeting_date: [{ required: true, message: '请选择会议日期', trigger: 'change' }],
}

function meetingStatusType(status: number) {
  return MEETING_STATUS_MAP[status]?.type || 'info'
}

async function loadCommitteeName() {
  try {
    const res: any = await (await fetch(`/api/v1/admin/committees/${committeeId}`)).json()
    committeeName.value = res?.committee_name || `委员会 #${committeeId}`
  } catch {
    committeeName.value = `委员会 #${committeeId}`
  }
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getMeetings(committeeId, {
      page: filter.page,
      page_size: filter.page_size,
      meeting_type: filter.meeting_type || undefined,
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
  filter.meeting_type = ''
  filter.keyword = ''
  filter.page = 1
  loadList()
}

function openCreate() {
  createForm.title = ''
  createForm.meeting_date = ''
  createForm.meeting_type = 'regular'
  createForm.location = ''
  createForm.agenda = ''
  createForm.minutes = ''
  createForm.decisions = ''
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
    await createMeeting(committeeId, createForm)
    ElMessage.success('会议记录创建成功')
    createVisible.value = false
    loadList()
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    creating.value = false
  }
}

function goBack() {
  router.push('/committees')
}

onMounted(() => {
  loadCommitteeName()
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
