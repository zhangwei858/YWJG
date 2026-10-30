<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>资质申请台</h2>
      <div class="flex gap-sm">
        <el-button :icon="Back" @click="$router.push({ name: 'CredentialList' })">返回列表</el-button>
        <el-button :icon="Document" @click="$router.push({ name: 'CredentialList' })">我的申请</el-button>
      </div>
    </div>

    <!-- 步骤条 -->
    <el-steps :active="activeStep" align-center class="mb-lg">
      <el-step title="选择医师" description="选择申请资质的医师" />
      <el-step title="选择资质类型" description="配置资质类型与范围" />
      <el-step title="提交申请" description="填写申请原因并提交" />
    </el-steps>

    <!-- 步骤1: 选择医师 -->
    <div v-show="activeStep === 0" class="step-panel">
      <el-form :inline="true" class="mb-md">
        <el-form-item label="搜索医师">
          <el-input
            v-model="physicianKeyword"
            placeholder="姓名/工号"
            clearable
            style="width: 240px"
            @keyup.enter="searchPhysicians"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="searchPhysicians">查询</el-button>
        </el-form-item>
      </el-form>

      <el-table
        :data="physicians"
        v-loading="physicianLoading"
        border
        highlight-current-row
        @current-change="handlePhysicianSelect"
      >
        <el-table-column prop="physician_code" label="工号" width="140" />
        <el-table-column prop="name" label="姓名" width="120" />
        <el-table-column prop="dept_name" label="科室" width="140" />
        <el-table-column prop="title_name" label="职称" width="120" />
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'info'" size="small">
              {{ row.status === 1 ? '在职' : '非在职' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="practice_scope" label="执业范围" min-width="120" />
      </el-table>

      <div class="flex-between mt-lg">
        <div v-if="selectedPhysician" class="selected-info">
          已选医师：<strong>{{ selectedPhysician.name }}</strong>
          （{{ selectedPhysician.physician_code }} / {{ selectedPhysician.dept_name }} / {{ selectedPhysician.title_name }}）
        </div>
        <el-button
          type="primary"
          :disabled="!selectedPhysician"
          :icon="ArrowRight"
          @click="activeStep = 1"
        >下一步</el-button>
      </div>
    </div>

    <!-- 步骤2: 选择资质类型 -->
    <div v-show="activeStep === 1" class="step-panel">
      <el-form :model="applyForm" label-width="120px" style="max-width: 640px">
        <el-form-item label="资质大类">
          <el-select v-model="applyForm.parentType" placeholder="请选择" @change="onParentChange" style="width: 240px">
            <el-option
              v-for="t in parentTypes"
              :key="t.type_code"
              :label="t.type_name"
              :value="t.type_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="资质子类型">
          <el-select v-model="applyForm.credential_type" placeholder="请选择" style="width: 280px">
            <el-option
              v-for="t in subTypes"
              :key="t.type_code"
              :label="t.type_name"
              :value="t.type_code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="授权范围">
          <el-input v-model="applyForm.scope" placeholder="如：限制使用级抗菌药物处方权" style="width: 400px" />
        </el-form-item>
        <el-form-item v-if="currentType" label="有效期">
          <el-tag type="info">{{ currentType.validity_years }} 年</el-tag>
        </el-form-item>
        <el-form-item v-if="currentType && currentType.need_training === 1" label="培训要求">
          <el-alert type="warning" :closable="false" show-icon>
            该资质需要培训合格证书：{{ currentType.training_doc || '培训合格证书' }}
          </el-alert>
        </el-form-item>
      </el-form>

      <div class="flex-between mt-lg">
        <el-button :icon="ArrowLeft" @click="activeStep = 0">上一步</el-button>
        <el-button
          type="primary"
          :disabled="!applyForm.credential_type"
          :icon="ArrowRight"
          @click="activeStep = 2"
        >下一步</el-button>
      </div>
    </div>

    <!-- 步骤3: 提交申请 -->
    <div v-show="activeStep === 2" class="step-panel">
      <el-form :model="applyForm" label-width="120px" style="max-width: 640px">
        <el-form-item label="申请医师">
          <el-input :model-value="selectedPhysician?.name + '（' + selectedPhysician?.physician_code + '）'" disabled />
        </el-form-item>
        <el-form-item label="资质类型">
          <el-input :model-value="currentType?.type_name || applyForm.credential_type" disabled />
        </el-form-item>
        <el-form-item label="授权范围">
          <el-input :model-value="applyForm.scope" disabled />
        </el-form-item>
        <el-form-item label="申请原因" required>
          <el-input
            v-model="applyForm.apply_reason"
            type="textarea"
            :rows="4"
            placeholder="请说明申请原因，如年度考核合格、新入职等"
          />
        </el-form-item>
        <el-form-item label="附件">
          <el-upload action="#" :auto-upload="false" :limit="3">
            <el-button :icon="Upload">上传培训合格证书</el-button>
            <template #tip>
              <div class="text-muted text-sm">仅 Demo：实际上传需对接文件服务，本轮预留</div>
            </template>
          </el-upload>
        </el-form-item>
      </el-form>

      <div class="flex-between mt-lg">
        <el-button :icon="ArrowLeft" @click="activeStep = 1">上一步</el-button>
        <el-button type="primary" :loading="submitting" :icon="Check" @click="handleSubmit">
          提交申请
        </el-button>
      </div>
    </div>

    <!-- 提交成功弹窗 -->
    <el-dialog v-model="successVisible" title="申请提交成功" width="480px">
      <el-result icon="success" title="资质申请已提交" sub-title="申请单号已生成，请等待审批">
        <template #extra>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="申请单号">{{ successResult.apply_no }}</el-descriptions-item>
            <el-descriptions-item label="资质ID">{{ successResult.credential_id }}</el-descriptions-item>
            <el-descriptions-item label="状态">待审批</el-descriptions-item>
          </el-descriptions>
        </template>
      </el-result>
      <template #footer>
        <el-button @click="successVisible = false">继续申请</el-button>
        <el-button type="primary" @click="$router.push({ name: 'CredentialList' })">返回列表</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Back, Document, Search, ArrowLeft, ArrowRight, Check, Upload } from '@element-plus/icons-vue'
import request from '@/utils/request'
import { listCredentialTypes, applyCredential, type CredentialType } from '@/api/credential'

interface PhysicianSimple {
  id: number
  physician_code: string
  name: string
  dept_name: string
  title_code: string
  title_name: string
  status: number
  practice_scope: string
}

const activeStep = ref(0)

// 步骤1
const physicianKeyword = ref('')
const physicians = ref<PhysicianSimple[]>([])
const physicianLoading = ref(false)
const selectedPhysician = ref<PhysicianSimple | null>(null)

// 步骤2/3
const credentialTypes = ref<CredentialType[]>([])
const applyForm = reactive({
  parentType: '',
  credential_type: '',
  scope: '',
  apply_reason: '',
})

const submitting = ref(false)
const successVisible = ref(false)
const successResult = reactive({ apply_no: '', credential_id: 0 })

const parentTypes = computed(() => credentialTypes.value.filter((t) => !t.parent_code))
const subTypes = computed(() =>
  credentialTypes.value.filter((t) => t.parent_code === applyForm.parentType),
)
const currentType = computed(() =>
  credentialTypes.value.find((t) => t.type_code === applyForm.credential_type),
)

async function searchPhysicians() {
  physicianLoading.value = true
  try {
    const res = await request.get('/physicians', {
      params: { keyword: physicianKeyword.value || undefined, page: 1, page_size: 20 },
    })
    physicians.value = res.items
  } finally {
    physicianLoading.value = false
  }
}

function handlePhysicianSelect(row: PhysicianSimple | null) {
  selectedPhysician.value = row
}

function onParentChange() {
  applyForm.credential_type = ''
}

async function handleSubmit() {
  if (!selectedPhysician.value) {
    ElMessage.warning('请先选择医师')
    activeStep.value = 0
    return
  }
  if (!applyForm.credential_type) {
    ElMessage.warning('请选择资质类型')
    activeStep.value = 1
    return
  }
  if (!applyForm.apply_reason.trim()) {
    ElMessage.warning('请填写申请原因')
    return
  }
  submitting.value = true
  try {
    const res = await applyCredential({
      physician_id: selectedPhysician.value.id,
      credential_type: applyForm.credential_type,
      scope: applyForm.scope || undefined,
      apply_reason: applyForm.apply_reason,
    })
    successResult.apply_no = res.apply_no
    successResult.credential_id = res.credential_id
    successVisible.value = true
    // 重置
    applyForm.apply_reason = ''
    applyForm.scope = ''
    applyForm.credential_type = ''
    applyForm.parentType = ''
    activeStep.value = 0
    selectedPhysician.value = null
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    credentialTypes.value = await listCredentialTypes()
    await searchPhysicians()
  } catch {
    // 请求类异常已由 request 拦截器统一弹出提示，此处静默避免双弹
  }
})
</script>

<style scoped>
.step-panel { min-height: 360px; }
.flex-between { display: flex; justify-content: space-between; align-items: center; }
.flex { display: flex; }
.gap-sm { gap: 8px; }
.mt-lg { margin-top: 24px; }
.mb-lg { margin-bottom: 24px; }
.selected-info { color: #606266; }
.text-muted { color: #909399; }
.text-sm { font-size: 12px; }
</style>
