<template>
  <div class="notice-list">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>通知公告</span>
          <div>
            <el-button type="primary" :icon="Plus" @click="openCreate">发布通知</el-button>
            <el-button :icon="Refresh" @click="loadList">刷新</el-button>
          </div>
        </div>
      </template>

      <el-form :inline="true" class="filter-form">
        <el-form-item label="类型">
          <el-select v-model="filter.notice_type" placeholder="全部" clearable style="width: 130px">
            <el-option label="普通" value="general" />
            <el-option label="紧急" value="urgent" />
            <el-option label="政策" value="policy" />
            <el-option label="红头文件" value="red_header" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" placeholder="全部" clearable style="width: 130px">
            <el-option label="草稿" :value="1" />
            <el-option label="已发布" :value="2" />
            <el-option label="已撤回" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filter.keyword" placeholder="标题/内容" clearable style="width: 200px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch">查询</el-button>
          <el-button @click="onReset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="list" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="title" label="标题" min-width="240">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewDetail(row.id)">{{ row.title }}</el-button>
          </template>
        </el-table-column>
        <el-table-column prop="notice_type_name" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="typeTagType(row.notice_type)" size="small">{{ row.notice_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="target_scope_name" label="范围" width="100" />
        <el-table-column prop="status_name" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="read_count" label="阅读数" width="80" />
        <el-table-column prop="publisher_name" label="发布人" width="100" />
        <el-table-column prop="published_at" label="发布时间" width="170" />
        <el-table-column prop="expire_date" label="过期日期" width="120" />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button size="small" link @click="viewDetail(row.id)">详情</el-button>
            <el-button v-if="row.status === 2" size="small" type="warning" link @click="onRevoke(row)">撤回</el-button>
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

    <!-- 创建通知对话框 -->
    <el-dialog v-model="createVisible" title="发布通知" width="720px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="标题" prop="title">
          <el-input v-model="form.title" maxlength="256" />
        </el-form-item>
        <el-form-item label="类型" prop="notice_type">
          <el-select v-model="form.notice_type" style="width: 200px">
            <el-option label="普通" value="general" />
            <el-option label="紧急" value="urgent" />
            <el-option label="政策" value="policy" />
            <el-option label="红头文件" value="red_header" />
          </el-select>
        </el-form-item>
        <el-form-item label="推送范围" prop="target_scope">
          <el-radio-group v-model="form.target_scope">
            <el-radio value="all">全员</el-radio>
            <el-radio value="department">指定科室</el-radio>
            <el-radio value="role">指定角色</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.target_scope === 'department'" label="目标科室">
          <el-input v-model="targetDeptIdsText" placeholder="科室ID，逗号分隔，如: 1, 2, 3" />
        </el-form-item>
        <el-form-item v-if="form.target_scope === 'role'" label="目标角色">
          <el-input v-model="targetRoleCodesText" placeholder="角色code，逗号分隔，如: admin, physician" />
        </el-form-item>
        <el-form-item label="内容" prop="content">
          <el-input v-model="form.content" type="textarea" :rows="6" />
        </el-form-item>
        <el-form-item label="过期日期">
          <el-date-picker v-model="form.expire_date" type="date" value-format="YYYY-MM-DD" style="width: 200px" />
        </el-form-item>
        <el-form-item label="发布方式">
          <el-radio-group v-model="form.publish">
            <el-radio :value="1">立即发布</el-radio>
            <el-radio :value="0">保存草稿</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { Plus, Refresh } from '@element-plus/icons-vue'
import { getNotices, createNotice, revokeNotice, type Notice, type NoticeCreateData } from '@/api/notice'

const router = useRouter()
const list = ref<Notice[]>([])
const loading = ref(false)
const total = ref(0)
const filter = reactive({
  page: 1, page_size: 10,
  notice_type: '', status: undefined as number | undefined, keyword: '',
})

const createVisible = ref(false)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive({
  title: '',
  notice_type: 'general' as NoticeCreateData['notice_type'],
  target_scope: 'all' as NoticeCreateData['target_scope'],
  content: '',
  expire_date: '',
  publish: 1,
})
const targetDeptIdsText = ref('')
const targetRoleCodesText = ref('')
const targetDeptIds = computed(() =>
  targetDeptIdsText.value.split(',').map((s) => parseInt(s.trim(), 10)).filter((n) => !isNaN(n)),
)
const targetRoleCodes = computed(() =>
  targetRoleCodesText.value.split(',').map((s) => s.trim()).filter(Boolean),
)
const rules = {
  title: [{ required: true, message: '请输入标题', trigger: 'blur' }],
  notice_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  target_scope: [{ required: true, message: '请选择推送范围', trigger: 'change' }],
  content: [{ required: true, message: '请输入内容', trigger: 'blur' }],
}

function typeTagType(t: string) {
  return ({ general: '', urgent: 'danger', policy: 'warning', red_header: 'success' } as const)[t] || 'info'
}
function statusTagType(s: number) {
  return ({ 1: 'info', 2: 'success', 3: 'warning' } as const)[s] || 'info'
}

async function loadList() {
  loading.value = true
  try {
    const res: any = await getNotices({
      page: filter.page, page_size: filter.page_size,
      notice_type: filter.notice_type || undefined,
      status: filter.status, keyword: filter.keyword || undefined,
    })
    list.value = res?.items || []
    total.value = res?.total || 0
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onSearch() { filter.page = 1; loadList() }
function onReset() {
  filter.notice_type = ''
  filter.status = undefined
  filter.keyword = ''
  filter.page = 1
  loadList()
}

function viewDetail(id: number) {
  router.push({ name: 'NoticeDetail', params: { id } })
}

function openCreate() {
  form.title = ''
  form.notice_type = 'general'
  form.target_scope = 'all'
  form.content = ''
  form.expire_date = ''
  form.publish = 1
  targetDeptIdsText.value = ''
  targetRoleCodesText.value = ''
  createVisible.value = true
}

async function submitCreate() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await createNotice({
        title: form.title,
        content: form.content,
        notice_type: form.notice_type,
        target_scope: form.target_scope,
        target_dept_ids: form.target_scope === 'department' ? targetDeptIds.value : undefined,
        target_role_codes: form.target_scope === 'role' ? targetRoleCodes.value : undefined,
        expire_date: form.expire_date || undefined,
        publish: form.publish,
      })
      ElMessage.success('通知已创建')
      createVisible.value = false
      loadList()
    } catch (e: any) {
      ElMessage.error(e.message || '创建失败')
    } finally {
      submitting.value = false
    }
  })
}

async function onRevoke(row: Notice) {
  try {
    await ElMessageBox.confirm(`确认撤回通知 "${row.title}"？`, '确认', { type: 'warning' })
    await revokeNotice(row.id)
    ElMessage.success('已撤回')
    loadList()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.message || '撤回失败')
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
