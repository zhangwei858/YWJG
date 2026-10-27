<template>
  <div class="page-card change-pw">
    <h2 class="mb-md">修改密码</h2>
    <el-alert
      v-if="expired"
      class="mb-md"
      type="warning"
      :closable="false"
      title="当前密码已过期"
      description="为保障账号安全，系统已拦截其它功能。修改成功后需要用新密码重新登录。"
    />

    <el-form ref="formRef" :model="form" :rules="rules" label-width="90px" style="max-width: 460px">
      <el-form-item label="账号">
        <el-input :value="auth.user?.username" disabled />
      </el-form-item>
      <el-form-item label="原密码" prop="old_password">
        <el-input v-model="form.old_password" type="password" show-password autocomplete="current-password" />
      </el-form-item>
      <el-form-item label="新密码" prop="new_password">
        <el-input v-model="form.new_password" type="password" show-password autocomplete="new-password" />
      </el-form-item>
      <el-form-item label="确认新密码" prop="confirm">
        <el-input v-model="form.confirm" type="password" show-password autocomplete="new-password" />
      </el-form-item>
      <el-form-item>
        <div class="policy">
          密码要求：至少 8 位；含大写字母/小写字母/数字/特殊字符中的至少 3 类；
          不能与用户名相同，不能与原密码相同，首尾不能有空格。
        </div>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="saving" @click="handleSubmit">提交</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { redirectToPortalLogin } from '@ywjg/shared/sso'
import { useAuthStore } from '@/stores/auth'
import { changeOwnPassword } from '@/api/auth'

const auth = useAuthStore()
const formRef = ref<FormInstance>()
const saving = ref(false)
const expired = computed(() => !!auth.user?.need_change_password)
const form = reactive({ old_password: '', new_password: '', confirm: '' })

const rules: FormRules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '新密码长度不能少于 8 位', trigger: 'blur' },
    {
      validator: (_r, v: string, cb) => {
        if (!v || v !== v.trim()) return cb(new Error('密码首尾不能有空格'))
        if (v.toLowerCase() === auth.user?.username?.toLowerCase()) return cb(new Error('密码不能与用户名相同'))
        const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^a-zA-Z0-9]/].filter((re) => re.test(v)).length
        return classes >= 3 ? cb() : cb(new Error('需含大写/小写/数字/特殊字符中的至少 3 类'))
      },
      trigger: 'blur',
    },
  ],
  confirm: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_r, v: string, cb) =>
        v === form.new_password ? cb() : cb(new Error('两次输入的新密码不一致')),
      trigger: 'blur',
    },
  ],
}

async function handleSubmit() {
  if (!formRef.value || !auth.user) return
  try {
    await formRef.value.validate()
    saving.value = true
    await changeOwnPassword(auth.user.id, form.old_password, form.new_password)
    ElMessage.success('密码已修改，请使用新密码重新登录')
    // 改密会 bump 令牌世代，当前 access/refresh token 立即失效 → 清理后回门户登录
    auth.reset()
    redirectToPortalLogin()
  } catch (e: any) {
    if (e?.message) ElMessage.error(e.message)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.change-pw {
  max-width: 640px;
}
.policy {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1.6;
}
</style>
