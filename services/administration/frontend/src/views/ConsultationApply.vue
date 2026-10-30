<template>
  <div class="consultation-apply">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>发起会诊申请</span>
          <el-button :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px" style="max-width: 700px">
        <el-form-item label="会诊类型" prop="type">
          <el-radio-group v-model="form.type">
            <el-radio value="internal">院内会诊</el-radio>
            <el-radio value="external">院外会诊</el-radio>
            <el-radio value="multidisciplinary">多学科会诊</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="申请科室" prop="apply_dept_id">
          <el-input-number v-model="form.apply_dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="目标科室">
          <el-input-number v-model="form.target_dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="目标医师">
          <el-input-number v-model="form.target_physician_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="会诊性质">
          <el-select v-model="form.consult_type" placeholder="请选择" clearable style="width: 200px">
            <el-option label="急会诊" value="急会诊" />
            <el-option label="普通会诊" value="普通会诊" />
          </el-select>
        </el-form-item>
        <el-form-item label="要求时间">
          <el-date-picker v-model="form.required_time" type="datetime" placeholder="选择时间" style="width: 240px" />
        </el-form-item>
        <el-form-item label="会诊理由" prop="consult_reason">
          <el-input v-model="form.consult_reason" type="textarea" :rows="5" placeholder="请详细描述会诊理由" />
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
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { applyConsultation } from '@/api/consultation'

const router = useRouter()
const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = reactive({
  type: 'internal' as 'internal' | 'external' | 'multidisciplinary',
  apply_dept_id: undefined as number | undefined,
  target_dept_id: undefined as number | undefined,
  target_physician_id: undefined as number | undefined,
  consult_type: '',
  required_time: '',
  consult_reason: '',
})

const rules = {
  type: [{ required: true, message: '请选择会诊类型', trigger: 'change' }],
  apply_dept_id: [{ required: true, message: '请输入申请科室', trigger: 'blur' }],
  consult_reason: [{ required: true, message: '请填写会诊理由', trigger: 'blur' }],
}

function goBack() {
  router.push({ name: 'ConsultationList' })
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await applyConsultation({
        type: form.type,
        apply_dept_id: form.apply_dept_id!,
        target_dept_id: form.target_dept_id,
        target_physician_id: form.target_physician_id,
        consult_type: form.consult_type || undefined,
        required_time: form.required_time || undefined,
        consult_reason: form.consult_reason,
      })
      ElMessage.success('会诊申请已提交')
      goBack()
    } catch (e: any) {
      ElMessage.error(e.message || '提交失败')
    } finally {
      submitting.value = false
    }
  })
}
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
