<template>
  <div class="new-tech-apply">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>申请新技术准入</span>
          <el-button @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="120px"
        class="form-content"
      >
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="技术名称" prop="tech_name">
              <el-input v-model="form.tech_name" placeholder="请输入技术名称" maxlength="255" show-word-limit />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="技术类别" prop="tech_category">
              <el-select v-model="form.tech_category" placeholder="请选择类别" clearable style="width: 100%">
                <el-option label="微创手术" value="微创手术" />
                <el-option label="介入治疗" value="介入治疗" />
                <el-option label="内镜技术" value="内镜技术" />
                <el-option label="移植技术" value="移植技术" />
                <el-option label="肿瘤治疗" value="肿瘤治疗" />
                <el-option label="心血管疾病" value="心血管疾病" />
                <el-option label="神经外科" value="神经外科" />
                <el-option label="其他" value="其他" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="申请人" prop="applicant_id">
              <el-select v-model="form.applicant_id" placeholder="请选择申请人" style="width: 100%">
                <el-option
                  v-for="p in physicians"
                  :key="p.id"
                  :label="`${p.name}（${p.dept_name}）`"
                  :value="p.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="申请科室" prop="apply_dept_id">
              <el-select v-model="form.apply_dept_id" placeholder="请选择科室" style="width: 100%">
                <el-option
                  v-for="d in departments"
                  :key="d.id"
                  :label="d.dept_name"
                  :value="d.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="技术介绍" prop="application">
          <el-input
            v-model="form.application"
            type="textarea"
            :rows="5"
            placeholder="请详细介绍该技术的应用范围、操作流程、预期效果等"
            maxlength="2000"
            show-word-limit
          />
        </el-form-item>

        <el-form-item label="风险评估">
          <el-input
            v-model="form.risk_assessment"
            type="textarea"
            :rows="3"
            placeholder="请评估该技术的风险等级及应对措施（可选）"
          />
        </el-form-item>

        <el-form-item label="文献参考">
          <el-input
            v-model="form.literature_ref"
            type="textarea"
            :rows="2"
            placeholder="相关文献或参考资料（可选）"
          />
        </el-form-item>

        <el-form-item label="预期效益">
          <el-input
            v-model="form.expected_benefit"
            type="textarea"
            :rows="2"
            placeholder="该技术预期带来的临床/经济/学术效益（可选）"
          />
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
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { createNewTech, type NewTechCreateData } from '@/api/newTech'

// 这里调用医师和科室接口，简化处理用硬编码示例
const physicianApi = '/physicians'
const departmentApi = '/departments'

const router = useRouter()

const formRef = ref()
const submitting = ref(false)
const physicians = ref<{ id: number; name: string; dept_name: string }[]>([])
const departments = ref<{ id: number; dept_name: string }[]>([])

const form = reactive<NewTechCreateData>({
  tech_name: '',
  tech_category: '',
  applicant_id: 0,
  apply_dept_id: 0,
  application: '',
})

const rules = {
  tech_name: [{ required: true, message: '请输入技术名称', trigger: 'blur' }],
  applicant_id: [{ required: true, message: '请选择申请人', trigger: 'change' }],
  apply_dept_id: [{ required: true, message: '请选择申请科室', trigger: 'change' }],
  application: [{ required: true, message: '请填写技术介绍', trigger: 'blur' }],
}

async function loadPhysicians() {
  try {
    const res: any = await (await fetch(`${(import.meta as any).env?.VITE_API_BASE || '/api/v1/admin'}/physicians?page=1&page_size=500`)).json()
    physicians.value = (res?.items || []).map((p: any) => ({
      id: p.id,
      name: p.name,
      dept_name: p.dept_name || '',
    }))
  } catch {
    // 静默失败，表单仍可提交
  }
}

async function loadDepartments() {
  try {
    const res: any = await (await fetch(`${(import.meta as any).env?.VITE_API_BASE || '/api/v1/admin'}/departments`)).json()
    departments.value = res?.items || res || []
  } catch {
    // 静默失败
  }
}

async function onSubmit() {
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    await createNewTech(form)
    ElMessage.success('申请已提交，等待审批')
    router.push('/new-tech')
  } catch (e: any) {
    ElMessage.error(e.message || '提交失败')
  } finally {
    submitting.value = false
  }
}

function goBack() {
  router.push('/new-tech')
}

onMounted(() => {
  loadPhysicians()
  loadDepartments()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.form-content {
  max-width: 900px;
}
</style>
