<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><FirstAidKit /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="route.path"
      :collapse="collapsed"
      background-color="transparent"
      text-color="rgba(199,210,254,0.75)"
      active-text-color="#c7d2fe"
      :collapse-transition="false"
      :default-openeds="openKeys"
      @select="handleSelect"
      @open="handleOpen"
      @close="handleClose"
      class="sidebar-menu"
    >
      <!-- 1. 医务人员与机构 -->
      <el-sub-menu index="personnel">
        <template #title>
          <el-icon><User /></el-icon>
          <span>医务人员与机构</span>
        </template>
        <el-menu-item index="/physicians" v-if="auth.hasPerm('physician:read')">医师档案</el-menu-item>
        <el-menu-item index="/departments" v-if="auth.hasPerm('department:read')">科室管理</el-menu-item>
        <el-menu-item index="/credentials" v-if="auth.hasPerm('credential:read')">资质授权</el-menu-item>
        <el-menu-item index="/committees" v-if="auth.hasPerm('committee:read')">委员会管理</el-menu-item>
      </el-sub-menu>

      <!-- 2. 医疗质量与安全 -->
      <el-sub-menu index="quality-safety">
        <template #title>
          <el-icon><TrendCharts /></el-icon>
          <span>医疗质量与安全</span>
        </template>
        <el-menu-item index="/ward-rounds" v-if="auth.hasPerm('ward_round:read')">三级查房</el-menu-item>
        <el-menu-item index="/drug-usage" v-if="auth.hasPerm('drug_usage:read')">合理用药</el-menu-item>
        <el-menu-item index="/mdt" v-if="auth.hasPerm('mdt:read')">MDT会诊</el-menu-item>
        <el-menu-item index="/new-tech" v-if="auth.hasPerm('new_tech:read')">新技术准入</el-menu-item>
        <el-menu-item index="/incidents" v-if="auth.hasPerm('incident:read')">不良事件</el-menu-item>
        <el-menu-item index="/complaints" v-if="auth.hasPerm('complaint:read')">医疗纠纷</el-menu-item>
      </el-sub-menu>

      <!-- 3. 风险风控预警 -->
      <el-sub-menu index="risk-warning">
        <template #title>
          <el-icon><Warning /></el-icon>
          <span>风险风控预警</span>
        </template>
        <el-menu-item index="/risks/rules" v-if="auth.hasPerm('risk:read')">预警规则</el-menu-item>
        <el-menu-item index="/risks/alerts" v-if="auth.hasPerm('risk:read')">预警记录</el-menu-item>
      </el-sub-menu>

      <!-- 4. 考核与教培管理 -->
      <el-sub-menu index="assessment-training">
        <template #title>
          <el-icon><Rank /></el-icon>
          <span>考核与教培管理</span>
        </template>
        <el-menu-item index="/assessments" v-if="auth.hasPerm('assessment:read')">医师考核</el-menu-item>
        <el-menu-item index="/virtues" v-if="auth.hasPerm('virtue:read')">医德医风</el-menu-item>
        <el-menu-item index="/training/courses" v-if="auth.hasPerm('training:read')">培训课程</el-menu-item>
        <el-menu-item index="/training/exams" v-if="auth.hasPerm('training:read')">考试管理</el-menu-item>
        <el-menu-item index="/training/scores" v-if="auth.hasPerm('training:read')">成绩统计</el-menu-item>
      </el-sub-menu>

      <!-- 5. 院务与日常办公 -->
      <el-sub-menu index="daily-office">
        <template #title>
          <el-icon><Notebook /></el-icon>
          <span>院务与日常办公</span>
        </template>
        <el-menu-item index="/schedules" v-if="auth.hasPerm('schedule:read')">排班管理</el-menu-item>
        <el-menu-item index="/notices" v-if="auth.hasPerm('notice:read')">通知公告</el-menu-item>
        <el-menu-item index="/policies" v-if="auth.hasPerm('policy:read')">制度体系</el-menu-item>
        <el-menu-item index="/surveys" v-if="auth.hasPerm('survey:read')">满意度调查</el-menu-item>
      </el-sub-menu>

      <!-- 6. 医务管理（保留原有入口） -->
      <el-sub-menu index="med-admin">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>医务管理</span>
        </template>
        <el-menu-item index="/med-admin" v-if="auth.hasPerm('med_admin:read')">医务管理</el-menu-item>
        <el-menu-item index="/supervisions" v-if="auth.hasPerm('supervision:read')">督导检查</el-menu-item>
        <el-menu-item index="/consultations" v-if="auth.hasPerm('consultation:read')">会诊管理</el-menu-item>
        <el-menu-item index="/surgery-reports" v-if="auth.hasPerm('surgery:read')">重大手术</el-menu-item>
        <el-menu-item index="/core-systems" v-if="auth.hasPerm('core_system:read')">核心制度</el-menu-item>
      </el-sub-menu>

      <!-- 7. 系统管理 -->
      <el-sub-menu index="system">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>系统管理</span>
        </template>
        <el-menu-item index="/system/users" v-if="auth.hasPerm('system_users')">用户管理</el-menu-item>
      </el-sub-menu>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import {
  User, Setting, Notebook, FirstAidKit, TrendCharts, Warning, Rank, ChatLineSquare,
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
const openKeys = ref<string[]>([])

function updateOpenKeys() {
  const path = route.path
  openKeys.value = []
  if (path.startsWith('/physicians') || path.startsWith('/departments') || path.startsWith('/credentials') || path.startsWith('/committees')) openKeys.value.push('personnel')
  if (path.startsWith('/ward-rounds') || path.startsWith('/drug-usage') || path.startsWith('/mdt') || path.startsWith('/new-tech') || path.startsWith('/incidents') || path.startsWith('/complaints')) openKeys.value.push('quality-safety')
  if (path.startsWith('/risks')) openKeys.value.push('risk-warning')
  if (path.startsWith('/assessments') || path.startsWith('/virtues') || path.startsWith('/training')) openKeys.value.push('assessment-training')
  if (path.startsWith('/schedules') || path.startsWith('/notices') || path.startsWith('/policies') || path.startsWith('/surveys')) openKeys.value.push('daily-office')
  if (path.startsWith('/med-admin') || path.startsWith('/supervisions') || path.startsWith('/consultations') || path.startsWith('/surgery-reports') || path.startsWith('/core-systems')) openKeys.value.push('med-admin')
  if (path.startsWith('/system')) openKeys.value.push('system')
}

function handleSelect(index: string) { router.push(index) }
function handleOpen() { updateOpenKeys() }
function handleClose() { updateOpenKeys() }

watch(() => route.path, updateOpenKeys, { immediate: true })
</script>

<style scoped>
.sidebar-wrapper {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #1e1b4b 0%, #312e81 100%);
  position: relative;
  overflow: hidden;
}
.sidebar-wrapper::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 40%;
  background: radial-gradient(ellipse at 50% 0%, rgba(99,102,241,0.15), transparent 70%);
  pointer-events: none;
}
.logo {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.5px;
  border-bottom: 1px solid rgba(129,140,248,0.10);
  flex-shrink: 0;
}
.sidebar-menu {
  flex: 1;
  overflow-y: auto;
  border: none;
  padding: 8px 0;
}
:deep(.el-menu) {
  background-color: transparent !important;
  border: none !important;
}
:deep(.el-menu-item), :deep(.el-sub-menu__title) {
  height: 44px !important;
  line-height: 44px !important;
  margin: 2px 8px !important;
  border-radius: 0 8px 8px 0 !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  color: rgba(199,210,254,0.75) !important;
}
:deep(.el-menu-item .el-icon), :deep(.el-sub-menu__title .el-icon) {
  color: rgba(199,210,254,0.75) !important;
  font-size: 16px !important;
}
:deep(.el-menu-item:hover), :deep(.el-sub-menu__title:hover) {
  background: rgba(99,102,241,0.08) !important;
  color: #c7d2fe !important;
}
:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(99,102,241,0.30), rgba(99,102,241,0.05)) !important;
  border-left: 3px solid #818cf8 !important;
  color: #fff !important;
  box-shadow: 0 0 12px rgba(99,102,241,0.15) !important;
  font-weight: 600 !important;
}
:deep(.el-menu-item.is-active .el-icon) {
  color: #818cf8 !important;
}
:deep(.el-menu--inline) {
  background-color: rgba(15,12,60,0.4) !important;
}
:deep(.el-menu--inline .el-menu-item) {
  height: 38px !important;
  line-height: 38px !important;
  font-size: 13px !important;
  color: rgba(199,210,254,0.6) !important;
}
</style>
