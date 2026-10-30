<template>
  <div class="header-wrapper flex-between">
    <div class="header-left flex">
      <el-icon class="collapse-btn" @click="userStore.toggleSidebar()">
        <Fold v-if="!userStore.sidebarCollapsed" />
        <Expand v-else />
      </el-icon>
      <el-breadcrumb separator="/" class="ml-md">
        <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
        <el-breadcrumb-item v-if="currentTitle">{{ currentTitle }}</el-breadcrumb-item>
      </el-breadcrumb>
    </div>
    <div class="header-right flex" style="gap: 12px; align-items: center;">
      <el-tag size="small" type="info">{{ auth.user?.role_name }}</el-tag>
      <el-dropdown @command="handleCommand">
        <span class="user-info flex" style="align-items: center; gap: 8px; cursor: pointer;">
          <el-avatar :size="28" icon="UserFilled" />
          <span>{{ auth.user?.real_name }}</span>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="change-password">修改密码</el-dropdown-item>
            <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <!-- 修改密码弹窗（UACA-P1A：自助改密入口，仅本人；密码过期死锁解除） -->
    <el-dialog v-model="pwdDialogVisible" title="修改密码" width="420px" append-to-body>
      <el-form ref="pwdFormRef" :model="pwdForm" :rules="pwdRules" label-width="90px">
        <el-form-item label="原密码" prop="old_password">
          <el-input v-model="pwdForm.old_password" type="password" show-password autocomplete="off" />
        </el-form-item>
        <el-form-item label="新密码" prop="new_password">
          <el-input v-model="pwdForm.new_password" type="password" show-password autocomplete="off" />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirm_password">
          <el-input v-model="pwdForm.confirm_password" type="password" show-password autocomplete="off" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="pwdSaving" @click="handleChangePassword">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Fold, Expand } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import { redirectToPortalLogin } from '@/utils/sso-init'
import { changeMyPassword } from '@/api/user'

const route = useRoute()
const auth = useAuthStore()
const userStore = useUserStore()

const currentTitle = computed(() => (route.meta.title as string) || '')

// ---- 修改密码（UACA-P1A）----
const pwdDialogVisible = ref(false)
const pwdSaving = ref(false)
const pwdFormRef = ref<FormInstance>()
const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: '',
})

const pwdRules: FormRules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '至少 8 位', trigger: 'blur' },
  ],
  confirm_password: [{ required: true, message: '请再次输入新密码', trigger: 'blur' }],
}

function openPasswordDialog() {
  Object.assign(pwdForm, { old_password: '', new_password: '', confirm_password: '' })
  pwdDialogVisible.value = true
}

async function handleChangePassword() {
  if (!pwdFormRef.value) return
  if (pwdForm.new_password !== pwdForm.confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  try {
    await pwdFormRef.value.validate()
  } catch {
    return
  }
  pwdSaving.value = true
  try {
    await changeMyPassword(auth.user!.id, pwdForm.old_password, pwdForm.new_password)
    pwdDialogVisible.value = false
    ElMessage.success('密码修改成功，请重新登录')
    // 改密后后端已 bump 令牌世代吊销全部旧 token：清理本地会话并回门户登录页
    await auth.logout()
    redirectToPortalLogin()
  } catch {
    // 拦截器已展示后端 message（密码策略/原密码不正确等），此处不再重复弹出
  } finally {
    pwdSaving.value = false
  }
}

async function handleCommand(command: string) {
  if (command === 'logout') {
    try {
      await ElMessageBox.confirm('确定退出登录吗？', '提示', { type: 'warning' })
      await auth.logout()
      ElMessage.success('已退出登录')
      // 子服务无独立登录页，退出后回门户登录页
      redirectToPortalLogin()
    } catch {
      // 取消
    }
  } else if (command === 'change-password') {
    openPasswordDialog()
  }
}
</script>

<style scoped>
.collapse-btn {
  font-size: 20px;
  cursor: pointer;
  color: var(--text-secondary);
}

.collapse-btn:hover {
  color: var(--primary);
}
</style>
