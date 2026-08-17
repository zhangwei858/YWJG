<template>
  <div class="login-page">
    <!-- 装饰背景 -->
    <div class="login-bg">
      <div class="bg-blob bg-blob-1"></div>
      <div class="bg-blob bg-blob-2"></div>
      <div class="bg-grid"></div>
    </div>

    <div class="login-wrapper">
      <!-- 左侧品牌区（仅大屏显示） -->
      <div class="login-brand">
        <div class="brand-icon-wrap">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="brand-icon">
            <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/>
            <path d="m12 15-3-3a2.18 2.18 0 0 1 0-3.09 2.44 2.44 0 0 1 3.09 0l3 3a2.18 2.18 0 0 1 0 3.09 2.44 2.44 0 0 1-3.09 0z"/>
            <circle cx="20" cy="4" r="2"/>
          </svg>
        </div>
        <h1 class="brand-title">医院医务监管系统</h1>
        <p class="brand-desc">Hospital Medical Supervision System</p>
        <div class="brand-features">
          <div class="feat-item">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            <span>核心制度智能执行监测</span>
          </div>
          <div class="feat-item">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            <span>不良事件实时预警分析</span>
          </div>
          <div class="feat-item">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
            <span>医师资质全周期管理</span>
          </div>
        </div>
      </div>

      <!-- 右侧登录卡 -->
      <div class="login-card">
        <div class="card-header">
          <h2 class="card-title">欢迎登录</h2>
          <p class="card-subtitle">请输入您的账号信息继续</p>
        </div>

        <!-- 登录方式切换 -->
        <div class="login-tabs">
          <button
            v-for="tab in tabs" :key="tab.key"
            class="tab-btn"
            :class="{ active: activeTab === tab.key }"
            @click="activeTab = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>

        <!-- 账号密码表单 -->
        <el-form
          v-if="activeTab === 'account'"
          ref="formRef"
          :model="form"
          :rules="rules"
          size="large"
          @keyup.enter="handleLogin"
          class="login-form"
        >
          <el-form-item prop="username">
            <el-input
              v-model="form.username"
              placeholder="请输入用户名"
              :prefix-icon="User"
              clearable
              autofocus
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              :prefix-icon="Lock"
              show-password
              clearable
            />
          </el-form-item>
          <el-button
            type="primary"
            class="login-btn"
            :loading="loading"
            @click="handleLogin"
            block
          >
            登 录
          </el-button>
        </el-form>

        <!-- APP 扫码登录 -->
        <div v-else class="qr-panel">
          <div class="qr-frame">
            <img
              src="https://api.qrserver.com/v1/create-qr-code/?size=200x200&data=https://hospital.medical-supervision.cn/app-login"
              alt="扫码登录二维码"
              class="qr-img"
            />
          </div>
          <p class="qr-tip-text">请使用 APP 扫描二维码登录</p>
        </div>

        <div class="demo-hint">
          <el-alert
            title="演示环境请使用管理员账号登录（详见项目文档）"
            type="info"
            :closable="false"
            show-icon
            class="hint-alert"
          />
        </div>
      </div>
    </div>

    <footer class="login-footer">
      © 2026 医院医务监管系统 · 第1轮 Demo 版
    </footer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const activeTab = ref('account')
const tabs = [
  { key: 'account', label: '账号登录' },
  { key: 'app',     label: 'APP 扫码' },
]

const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

/**
 * 登录成功后的跳转目标解析：
 * - 门户内部路径（router 有匹配）→ SPA 内跳转
 * - 子服务地址（生产网关同源子路径 / 开发 localhost 端口）→ 整页跳转
 * - 其他外域 → 拒绝（防钓鱼跳转），回门户首页
 */
function resolveRedirect(raw: unknown, done: (path?: string) => void): void {
  if (typeof raw !== 'string' || !raw) { done(); return }
  try {
    const u = new URL(raw, window.location.origin)
    const trusted = u.origin === window.location.origin
      || u.hostname === 'localhost' || u.hostname === '127.0.0.1'
    if (!trusted) { done(); return }
    if (u.origin !== window.location.origin) { window.location.href = u.toString(); return }
    const path = u.pathname + u.search + u.hash
    if (router.resolve(path).matched.length) { done(path) } else { window.location.href = path }
  } catch { done() }
}

async function handleLogin() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    loading.value = true
    await auth.login(form)
    ElMessage.success(`欢迎回来，${auth.user?.real_name}`)
    resolveRedirect(route.query.redirect, (path?: string) => router.push(path || '/'))
  } catch { /* 错误已在拦截器提示 */ }
  finally { loading.value = false }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  background: #0f172a;
  position: relative; overflow: hidden;
}

/* 装饰背景 */
.login-bg { position: absolute; inset: 0; overflow: hidden; }
.bg-blob { position: absolute; border-radius: 50%; filter: blur(80px); opacity: .35; }
.bg-blob-1 { width: 600px; height: 600px; top: -15%; left: -10%; background: #3b82f6; }
.bg-blob-2 { width: 500px; height: 500px; bottom: -15%; right: -8%; background: #0ea5e9; }
.bg-grid {
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px);
  background-size: 48px 48px;
}

/* 主容器 */
.login-wrapper {
  display: flex; align-items: stretch;
  width: 900px; max-width: 94vw;
  background: var(--bg-card);
  border-radius: var(--radius-xl);
  box-shadow: 0 25px 60px rgba(0,0,0,.35);
  overflow: hidden; position: relative; z-index: 1;
  min-height: 520px;
}

/* 左侧品牌 */
.login-brand {
  flex: 1; padding: 48px 40px;
  background: linear-gradient(135deg, #1a365d 0%, #1e3a5f 60%, #1e3a5f 100%);
  color: #fff; display: flex; flex-direction: column; justify-content: center; gap: 28px;
}
.brand-icon-wrap {
  width: 52px; height: 52px; border-radius: 14px;
  background: rgba(255,255,255,.12); backdrop-filter: blur(8px);
  display: flex; align-items: center; justify-content: center;
}
.brand-icon { width: 28px; height: 28px; color: #a5b4fc; }
.brand-title { font-size: 22px; font-weight: 700; margin: 0; letter-spacing: .5px; }
.brand-desc { font-size: 12px; color: rgba(165,180,252,.7); letter-spacing: 1.5px; text-transform: uppercase; margin-top: -16px; }
.brand-features { display: flex; flex-direction: column; gap: 12px; }
.feat-item { display: flex; align-items: center; gap: 10px; font-size: 13px; color: rgba(255,255,255,.8); }
.feat-item svg { color: #34d399; flex-shrink: 0; }

/* 右侧登录卡 */
.login-card {
  width: 380px; flex-shrink: 0;
  padding: 40px 32px;
  display: flex; flex-direction: column;
}
.card-header { margin-bottom: 28px; }
.card-title { font-size: 22px; font-weight: 700; color: var(--text-primary); margin: 0 0 4px; }
.card-subtitle { font-size: 13px; color: var(--text-muted); margin: 0; }

/* 登录方式 tab */
.login-tabs { display: flex; background: var(--bg-page); border-radius: var(--radius-md); padding: 3px; margin-bottom: 24px; }
.tab-btn {
  flex: 1; padding: 8px 0; border: none; border-radius: 8px;
  background: transparent; font-size: 13px; font-weight: 500;
  color: var(--text-secondary); cursor: pointer; transition: all .15s;
}
.tab-btn.active { background: var(--bg-card); color: var(--primary); box-shadow: var(--shadow-sm); font-weight: 600; }
.tab-btn:hover:not(.active) { color: var(--text-primary); }

.login-form { flex: 1; }
.login-btn { margin-top: 8px; height: 44px; font-size: 15px; font-weight: 600; border-radius: var(--radius-md); }

/* 扫码 */
.qr-panel { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; padding: 20px 0; }
.qr-frame {
  padding: 10px; background: #fff; border-radius: var(--radius-md);
  border: 1px solid var(--border-color); box-shadow: var(--shadow-sm);
}
.qr-img { width: 180px; height: 180px; display: block; }
.qr-tip-text { font-size: 12px; color: var(--text-muted); }

.demo-hint { margin-top: 20px; }
.hint-alert :deep(.el-alert__title) { font-size: 12px; color: var(--text-secondary); }

/* 底部 */
.login-footer {
  position: absolute; bottom: 20px;
  font-size: 12px; color: rgba(255,255,255,.4); z-index: 1;
}

/* 响应式 */
@media (max-width: 768px) {
  .login-wrapper { flex-direction: column; max-width: 420px; }
  .login-brand { display: none; }
  .login-card { width: 100%; padding: 32px 24px; }
}
</style>
