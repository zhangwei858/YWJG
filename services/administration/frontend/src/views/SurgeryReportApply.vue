<template>
  <div class="surgery-report-apply">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>提交重大手术报告</span>
          <el-button :icon="ArrowLeft" @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px" style="max-width: 700px">
        <el-form-item label="主刀医师" prop="physician_id">
          <el-input-number v-model="form.physician_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="科室">
          <el-input-number v-model="form.dept_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="手术名称" prop="surgery_name">
          <el-input v-model="form.surgery_name" placeholder="请输入手术名称" maxlength="128" />
        </el-form-item>
        <el-form-item label="手术级别" prop="surgery_level">
          <el-select v-model="form.surgery_level" placeholder="请选择" style="width: 200px">
            <el-option label="一级手术" :value="1" />
            <el-option label="二级手术" :value="2" />
            <el-option label="三级手术" :value="3" />
            <el-option label="四级手术" :value="4" />
          </el-select>
        </el-form-item>
        <el-form-item label="手术日期" prop="surgery_date">
          <el-date-picker v-model="form.surgery_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 240px" />
        </el-form-item>
        <el-form-item label="麻醉医师">
          <el-input-number v-model="form.anesthesiologist_id" :min="1" controls-position="right" style="width: 200px" />
        </el-form-item>
        <el-form-item label="助手ID">
          <el-input v-model="assistantIdsText" placeholder="多个ID用逗号分隔，如: 101, 102" />
        </el-form-item>
        <el-form-item label="报告理由">
          <el-input v-model="form.report_reason" type="textarea" :rows="4" placeholder="请描述手术指征、特殊情况等" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="onSubmit">提交报告</el-button>
          <el-button @click="goBack">取消</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance } from 'element-plus'
import { ArrowLeft } from '@element-plus/icons-vue'
import { applySurgeryReport } from '@/api/surgery'

const router = useRouter()
const formRef = ref<FormInstance>()
const submitting = ref(false)

const form = reactive({
  physician_id: undefined as number | undefined,
  dept_id: undefined as number | undefined,
  surgery_name: '',
  surgery_level: undefined as number | undefined,
  surgery_date: '',
  anesthesiologist_id: undefined as number | undefined,
  report_reason: '',
})

const assistantIdsText = ref('')
const assistantIds = computed(() => {
  if (!assistantIdsText.value.trim()) return []
  return assistantIdsText.value
    .split(',')
    .map((s) => parseInt(s.trim(), 10))
    .filter((n) => !isNaN(n))
})

const rules = {
  physician_id: [{ required: true, message: '请输入主刀医师ID', trigger: 'blur' }],
  surgery_name: [{ required: true, message: '请输入手术名称', trigger: 'blur' }],
  surgery_level: [{ required: true, message: '请选择手术级别', trigger: 'change' }],
  surgery_date: [{ required: true, message: '请选择手术日期', trigger: 'change' }],
}

function goBack() {
  router.push({ name: 'SurgeryReportList' })
}

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await applySurgeryReport({
        physician_id: form.physician_id!,
        dept_id: form.dept_id,
        surgery_name: form.surgery_name,
        surgery_level: form.surgery_level!,
        surgery_date: form.surgery_date,
        anesthesiologist_id: form.anesthesiologist_id,
        assistant_ids: assistantIds.value.length ? assistantIds.value : undefined,
        report_reason: form.report_reason || undefined,
      })
      ElMessage.success('手术报告已提交')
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
