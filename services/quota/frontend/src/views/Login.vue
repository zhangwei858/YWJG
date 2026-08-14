<template>
  <div class="login-page">
    <div class="login-box">
      <div class="login-header">
        <el-icon size="48" color="#1A73E8"><FirstAidKit /></el-icon>
        <h1 class="title">医院医务监管系统</h1>
        <p class="subtitle">Hospital Medical Supervision System</p>
      </div>

      <!-- 登录方式切换：仅保留账号登录和APP登录 -->
      <div class="login-tabs">
        <div
          class="tab-item"
          :class="{ active: activeTab === 'account' }"
          @click="activeTab = 'account'"
        >
          账号登录
        </div>
        <div
          class="tab-item"
          :class="{ active: activeTab === 'app' }"
          @click="activeTab = 'app'"
        >
          APP登录
        </div>
      </div>

      <!-- 账号密码登录（默认） -->
      <el-form
        v-if="activeTab === 'account'"
        ref="formRef"
        :model="form"
        :rules="rules"
        size="large"
        @keyup.enter="handleLogin"
      >
        <el-form-item prop="username">
          <el-input
            v-model="form.username"
            placeholder="用户名"
            :prefix-icon="User"
            clearable
          />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="密码"
            :prefix-icon="Lock"
            show-password
            clearable
          />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            class="login-btn"
            :loading="loading"
            @click="handleLogin"
          >
            登 录
          </el-button>
        </el-form-item>
      </el-form>

      <!-- APP 扫码登录 -->
      <div v-else class="qr-panel">
        <div class="qr-wrapper">
          <img
            src="https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=https://hospital.medical-supervision.cn/app-login"
            alt="扫码登录"
            class="qr-img"
          />
          <div class="qr-tip">
            <img
              src="https://img.icons8.com/color/48/android-os.png"
              alt="APP"
              class="app-icon"
            />
            <p>请使用 APP 扫描二维码登录</p>
          </div>
        </div>
      </div>

      <div class="demo-tip">
        <el-alert
          title="Demo 账号"
          type="info"
          :closable="false"
          show-icon
        >
          <div>管理员：user_admin / Test@123</div>
          <div>医务科：user_med_admin / Test@123</div>
          <div>医师：user_phys_0001 / Test@123</div>
        </el-alert>
      </div>
    </div>

    <div class="footer">
      © 2026 医院医务监管系统 · 第1轮 Demo 版
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { User, Lock, FirstAidKit } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const activeTab = ref('account')
const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({
  username: 'user_admin',
  password: 'Test@123',
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    loading.value = true
    await auth.login(form)
    ElMessage.success(`欢迎回来，${auth.user?.real_name}`)
    const redirect = (route.query.redirect as string) || '/'
    router.push(redirect)
  } catch (e) {
    // 错误已在拦截器提示
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1A73E8 0%, #0d47a1 100%);
  position: relative;
  overflow: hidden;
}

.login-page::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 20% 30%, rgba(255,255,255,0.1) 0%, transparent 50%),
    radial-gradient(circle at 80% 70%, rgba(255,255,255,0.08) 0%, transparent 50%);
}

.login-box {
  width: 420px;
  padding: 40px 32px 32px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.2);
  position: relative;
  z-index: 1;
}

.login-header {
  text-align: center;
  margin-bottom: 28px;
}

.title {
  margin: 12px 0 4px;
  font-size: 22px;
  color: #1D2129;
  font-weight: 600;
}

.subtitle {
  font-size: 12px;
  color: #86909C;
  letter-spacing: 1px;
}

/* 登录方式 tab */
.login-tabs {
  display: flex;
  justify-content: center;
  margin-bottom: 24px;
  border-bottom: 1px solid var(--border-color);
}

.tab-item {
  flex: 1;
  text-align: center;
  padding: 10px 0;
  font-size: 14px;
  color: var(--text-tertiary);
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
}

.tab-item:hover {
  color: var(--primary);
}

.tab-item.active {
  color: var(--primary);
  font-weight: 600;
}

.tab-item.active::after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 50%;
  transform: translateX(-50%);
  width: 40px;
  height: 2px;
  background: var(--primary);
  border-radius: 1px;
}

/* 二维码面板 */
.qr-panel {
  display: flex;
  justify-content: center;
  padding: 8px 0;
}

.qr-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.qr-img {
  width: 180px;
  height: 180px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  padding: 8px;
  background: #fff;
}

.qr-tip {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.app-icon {
  width: 32px;
  height: 32px;
}

.qr-tip p {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

.login-btn {
  width: 100%;
}

.demo-tip {
  margin-top: 16px;
}

.footer {
  position: absolute;
  bottom: 16px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 12px;
  z-index: 1;
}
</style>
