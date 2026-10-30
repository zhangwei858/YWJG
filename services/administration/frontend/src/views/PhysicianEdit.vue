<template>
  <div class="page-card">
    <div class="flex-between mb-md">
      <h2>{{ isEdit ? '编辑医师' : '新建医师' }}</h2>
      <el-button :icon="ArrowLeft" @click="router.back()">返回</el-button>
    </div>

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="100px"
      v-loading="loading"
    >
      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="工号">
            <el-input v-model="form.physician_code" placeholder="留空自动生成" :disabled="isEdit" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="执业证号" prop="practitioner_no">
            <el-input v-model="form.practitioner_no" :disabled="isEdit" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="姓名" prop="name">
            <el-input v-model="form.name" />
          </el-form-item>
        </el-col>
        <el-col :span="6">
          <el-form-item label="性别" prop="gender">
            <el-radio-group v-model="form.gender">
              <el-radio :label="1">男</el-radio>
              <el-radio :label="2">女</el-radio>
            </el-radio-group>
          </el-form-item>
        </el-col>
        <el-col :span="6">
          <el-form-item label="出生日期">
            <el-date-picker v-model="form.birth_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="科室" prop="dept_id">
            <el-select v-model="form.dept_id" filterable placeholder="选择科室" style="width: 100%">
              <el-option v-for="d in depts" :key="d.id" :label="d.dept_name" :value="d.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="入职日期" prop="hire_date">
            <el-date-picker v-model="form.hire_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="8">
          <el-form-item label="职称代码">
            <el-select v-model="form.title_code" placeholder="选择职称" style="width: 100%" @change="onTitleChange">
              <el-option label="主任医师" value="081" />
              <el-option label="副主任医师" value="071" />
              <el-option label="主治医师" value="061" />
              <el-option label="住院医师" value="051" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item label="执业类别">
            <el-select v-model="form.practice_category" style="width: 100%">
              <el-option label="临床" value="临床" />
              <el-option label="口腔" value="口腔" />
              <el-option label="公卫" value="公卫" />
              <el-option label="中医" value="中医" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item label="执业地点">
            <el-input v-model="form.practice_location" placeholder="本院" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item label="执业范围">
            <el-input v-model="form.practice_scope" />
          </el-form-item>
        </el-col>
        <el-col :span="6">
          <el-form-item label="手机号">
            <el-input v-model="form.phone" placeholder="13800138000" />
          </el-form-item>
        </el-col>
        <el-col :span="6">
          <el-form-item label="身份证号">
            <el-input v-model="form.id_card" placeholder="110101199001011234" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-divider content-position="left">教育经历</el-divider>
      <div v-for="(edu, idx) in form.education" :key="idx" class="edu-row">
        <el-row :gutter="10">
          <el-col :span="3">
            <el-select v-model="edu.education_level" placeholder="学历">
              <el-option label="博士" value="博士" />
              <el-option label="硕士" value="硕士" />
              <el-option label="本科" value="本科" />
              <el-option label="大专" value="大专" />
            </el-select>
          </el-col>
          <el-col :span="6">
            <el-input v-model="edu.school" placeholder="学校" />
          </el-col>
          <el-col :span="4">
            <el-input v-model="edu.major" placeholder="专业" />
          </el-col>
          <el-col :span="3">
            <el-input v-model="edu.degree" placeholder="学位" />
          </el-col>
          <el-col :span="4">
            <el-date-picker v-model="edu.graduate_date" type="date" value-format="YYYY-MM-DD" placeholder="毕业日期" style="width: 100%" />
          </el-col>
          <el-col :span="2">
            <el-checkbox v-model="edu.is_primary" :true-label="1" :false-label="0">最高</el-checkbox>
          </el-col>
          <el-col :span="2">
            <el-button link type="danger" :icon="Delete" @click="removeEdu(idx)" />
          </el-col>
        </el-row>
      </div>
      <el-button :icon="Plus" plain style="margin-top: 8px" @click="addEdu">添加教育经历</el-button>

      <el-divider />
      <div style="text-align: right;">
        <el-button @click="router.back()">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </div>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft, Plus, Delete } from '@element-plus/icons-vue'
import {
  getPhysician,
  createPhysician,
  updatePhysician,
} from '@/api/physician'
import { listDepartmentsFlat, type Department } from '@/api/department'

const route = useRoute()
const router = useRouter()

const id = computed(() => Number(route.params.id) || 0)
const isEdit = computed(() => id.value > 0)

const formRef = ref<FormInstance>()
const loading = ref(false)
const saving = ref(false)
const depts = ref<Department[]>([])

const form = reactive<any>({
  physician_code: '',
  practitioner_no: '',
  name: '',
  gender: 1,
  birth_date: '',
  dept_id: undefined,
  title_code: '',
  title_name: '',
  practice_category: '临床',
  practice_scope: '',
  practice_location: '本院',
  hire_date: '',
  phone: '',
  id_card: '',
  education: [],
})

const rules: FormRules = {
  practitioner_no: [{ required: true, message: '请输入执业证号', trigger: 'blur' }],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  gender: [{ required: true, message: '请选择性别', trigger: 'change' }],
  dept_id: [{ required: true, message: '请选择科室', trigger: 'change' }],
  hire_date: [{ required: true, message: '请选择入职日期', trigger: 'change' }],
}

function onTitleChange(val: string) {
  const map: Record<string, string> = {
    '081': '主任医师', '071': '副主任医师',
    '061': '主治医师', '051': '住院医师',
  }
  form.title_name = map[val] || ''
}

function addEdu() {
  form.education.push({
    education_level: '本科',
    school: '',
    major: '',
    degree: '',
    graduate_date: '',
    is_primary: 0,
  })
}

function removeEdu(idx: number) {
  form.education.splice(idx, 1)
}

async function loadData() {
  if (!isEdit.value) return
  loading.value = true
  try {
    const detail = await getPhysician(id.value)
    Object.assign(form, {
      physician_code: detail.physician_code,
      practitioner_no: detail.practitioner_no,
      name: detail.name,
      gender: detail.gender,
      birth_date: detail.birth_date,
      dept_id: detail.dept_id,
      title_code: detail.title_code,
      title_name: detail.title_name,
      practice_category: detail.practice_category,
      practice_scope: detail.practice_scope,
      practice_location: detail.practice_location,
      hire_date: detail.hire_date,
      phone: detail.phone,
    })
    form.education = (detail.education || []).map((e) => ({
      id: e.id,
      education_level: e.education_level,
      school: e.school,
      major: e.major,
      degree: e.degree,
      graduate_date: e.graduate_date,
      is_primary: e.is_primary,
    }))
  } finally {
    loading.value = false
  }
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true

    if (isEdit.value) {
      // 更新（不传 education，单独处理）
      const { education, physician_code, practitioner_no, ...updateData } = form
      await updatePhysician(id.value, updateData)
      ElMessage.success('保存成功')
    } else {
      // 新建（含教育经历）
      await createPhysician(form)
      ElMessage.success('创建成功')
    }
    router.push({ name: 'PhysicianList' })
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    depts.value = await listDepartmentsFlat()
    await loadData()
  } catch {
    // 请求类异常已由 request 拦截器统一弹出提示，此处静默避免双弹
  }
})
</script>

<style scoped>
.edu-row {
  margin-bottom: 8px;
  padding: 8px;
  background: var(--bg-hover);
  border-radius: 6px;
}
</style>
