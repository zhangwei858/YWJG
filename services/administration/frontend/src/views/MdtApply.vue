<template>
  <div class="mdt-apply">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>申请 MDT 会诊</span>
          <el-button :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="110px"
        style="max-width: 700px"
      >
        <el-form-item label="MDT 标题" prop="title">
          <el-input v-model="form.title" placeholder="请输入 MDT 会诊标题" maxlength="255" show-word-limit />
        </el-form-item>
        <el-form-item label="疾病类型" prop="disease_type">
          <el-input v-model="form.disease_type" placeholder="请输入疾病类型（可选）" maxlength="128" show-word-limit />
        </el-form-item>
        <el-form-item label="申请科室" prop="apply_dept_id">
          <el-select v-model="form.apply_dept_id" placeholder="请选择申请科室" style="width: 240px" filterable>
            <el-option v-for="d in departments" :key="d.id" :label="d.dept_name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="申请理由" prop="apply_reason">
          <el-input
            v-model="form.apply_reason"
            type="textarea"
            :rows="5"
            placeholder="请详细描述申请理由及病情摘要"
            maxlength="2000"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="计划时间">
          <el-date-picker
            v-model="form.planned_time"
            type="datetime"
            placeholder="选择计划时间（可选）"
            style="width: 260px"
            format="YYYY-MM-DD HH:mm"
            value-format="x"
          />
        </el-form-item>
        <el-form-item label="地点">
          <el-input v-model="form.location" placeholder="请输入会诊地点（可选）" maxlength="255" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="onSubmit">提交申请</el-button>
          <el-button @click="goBack">取消</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { applyMdt } from '@/api/mdt'
import { listDepartmentsFlat } from '@/api/department'

const router = useRouter()
const formRef = ref<FormInstance>()
const submitting = ref(false)
const departments = ref<any[]>([])

const form = reactive({
  title: '',
  disease_type: '',
  apply_dept_id: undefined as number | undefined,
  apply_reason: '',
  planned_time: undefined as number | undefined,
  location: '',
})

const rules = {
  title: [{ required: true, message: '请输入 MDT 标题', trigger: 'blur' }],
  apply_dept_id: [{ required: true, message: '请选择申请科室', trigger: 'change' }],
  apply_reason: [{ required: true, message: '请填写申请理由', trigger: 'blur' }],
}

async function loadDepartments() {
  try {
    const res = await listDepartmentsFlat()
    departments.value = Array.isArray(res) ? res : []
  } catch {
    // 忽略
  }
}

function goBack() {
  router.push({ name: 'MdtList' })
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await applyMdt({
        title: form.title,
        disease_type: form.disease_type || undefined,
        apply_dept_id: form.apply_dept_id!,
        apply_reason: form.apply_reason,
        planned_time: form.planned_time ? new Date(form.planned_time).toISOString() : undefined,
        location: form.location || undefined,
      })
      ElMessage.success('MDT 申请已提交')
      goBack()
    } catch (e: any) {
      ElMessage.error(e.message || '提交失败')
    } finally {
      submitting.value = false
    }
  })
}

onMounted(() => {
  loadDepartments()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
