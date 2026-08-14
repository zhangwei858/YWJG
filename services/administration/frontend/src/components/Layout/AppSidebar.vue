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
      <!-- 医政管理 -->
      <el-sub-menu index="medical-supervision">
        <template #title>
          <el-icon><User /></el-icon>
          <span>医政管理</span>
        </template>
        <el-menu-item index="/physicians" v-if="auth.hasPerm('physician:read')">医师档案</el-menu-item>
        <el-menu-item index="/departments" v-if="auth.hasPerm('department:read')">科室管理</el-menu-item>
        <el-menu-item index="/credentials" v-if="auth.hasPerm('credential:read')">资质授权</el-menu-item>
        <el-menu-item index="/schedules" v-if="auth.hasPerm('schedule:read')">排班管理</el-menu-item>
      </el-sub-menu>

      <!-- 医疗质量管理 -->
      <el-sub-menu index="quality-control">
        <template #title>
          <el-icon><TrendCharts /></el-icon>
          <span>医疗质量管理</span>
        </template>
        <el-menu-item index="/ward-rounds" v-if="auth.hasPerm('ward_round:read')">三级查房</el-menu-item>
        <el-menu-item index="/drug-usage" v-if="auth.hasPerm('drug_usage:read')">合理用药</el-menu-item>
      </el-sub-menu>

      <!-- 预警与质控 -->
      <el-sub-menu index="warnings">
        <template #title>
          <el-icon><Warning /></el-icon>
          <span>预警管理</span>
        </template>
        <el-menu-item index="/qc-alerts" v-if="auth.hasPerm('qc_alert:read')">预警管理</el-menu-item>
        <el-menu-item index="/incidents" v-if="auth.hasPerm('incident:read')">不良事件</el-menu-item>
      </el-sub-menu>

      <!-- 医务管理 -->
      <el-sub-menu index="med-admin">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>医务管理</span>
        </template>
        <el-menu-item index="/med-admin" v-if="auth.hasPerm('med_admin:read')">医务管理</el-menu-item>
        <el-menu-item index="/supervisions" v-if="auth.hasPerm('supervision:read')">督导检查</el-menu-item>
        <el-menu-item index="/consultations" v-if="auth.hasPerm('consultation:read')">会诊管理</el-menu-item>
        <el-menu-item index="/surgery-reports" v-if="auth.hasPerm('surgery:read')">重大手术</el-menu-item>
      </el-sub-menu>

      <!-- 系统管理 -->
      <el-sub-menu index="system">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>系统管理</span>
        </template>
        <el-menu-item index="/system/users" v-if="auth.hasPerm('system_users')">用户管理</el-menu-item>
      </el-sub-menu>

      <!-- 医政业务 -->
      <el-sub-menu index="medical-business">
        <template #title>
          <el-icon><Star /></el-icon>
          <span>医政业务</span>
        </template>
        <el-menu-item index="/virtues" v-if="auth.hasPerm('virtue:read')">医德医风</el-menu-item>
        <el-menu-item index="/notices" v-if="auth.hasPerm('notice:read')">通知公告</el-menu-item>
        <el-menu-item index="/policies" v-if="auth.hasPerm('policy:read')">制度文档</el-menu-item>
      </el-sub-menu>

      <!-- 医疗纠纷 -->
      <el-sub-menu index="complaints">
        <template #title>
          <el-icon><BellFilled /></el-icon>
          <span>医疗纠纷</span>
        </template>
        <el-menu-item index="/complaints" v-if="auth.hasPerm('complaint:read')">投诉管理</el-menu-item>
      </el-sub-menu>

      <!-- 核心制度 -->
      <el-sub-menu index="core-systems">
        <template #title>
          <el-icon><DocumentChecked /></el-icon>
          <span>核心制度</span>
        </template>
        <el-menu-item index="/core-systems" v-if="auth.hasPerm('core_system:read')">制度执行</el-menu-item>
      </el-sub-menu>

      <!-- MDT管理 -->
      <el-sub-menu index="mdt">
        <template #title>
          <el-icon><Share /></el-icon>
          <span>MDT管理</span>
        </template>
        <el-menu-item index="/mdt" v-if="auth.hasPerm('mdt:read')">MDT会诊</el-menu-item>
      </el-sub-menu>

      <!-- 培训考试 -->
      <el-sub-menu index="training">
        <template #title>
          <el-icon><VideoPlay /></el-icon>
          <span>培训考试</span>
        </template>
        <el-menu-item index="/training/courses" v-if="auth.hasPerm('training:read')">培训课程</el-menu-item>
        <el-menu-item index="/training/exams" v-if="auth.hasPerm('training:read')">考试管理</el-menu-item>
        <el-menu-item index="/training/scores" v-if="auth.hasPerm('training:read')">成绩统计</el-menu-item>
      </el-sub-menu>

      <!-- 风险预警 -->
      <el-sub-menu index="risks">
        <template #title>
          <el-icon><Warning /></el-icon>
          <span>风险预警</span>
        </template>
        <el-menu-item index="/risks/rules" v-if="auth.hasPerm('risk:read')">预警规则</el-menu-item>
        <el-menu-item index="/risks/alerts" v-if="auth.hasPerm('risk:read')">预警记录</el-menu-item>
      </el-sub-menu>

      <!-- 医师考核 -->
      <el-sub-menu index="assessments">
        <template #title>
          <el-icon><Rank /></el-icon>
          <span>医师考核</span>
        </template>
        <el-menu-item index="/assessments" v-if="auth.hasPerm('assessment:read')">考核管理</el-menu-item>
      </el-sub-menu>

      <!-- 新技术准入 -->
      <el-sub-menu index="new-tech">
        <template #title>
          <el-icon><Lightning /></el-icon>
          <span>新技术准入</span>
        </template>
        <el-menu-item index="/new-tech" v-if="auth.hasPerm('new_tech:read')">准入管理</el-menu-item>
      </el-sub-menu>

      <!-- 委员会管理 -->
      <el-sub-menu index="committees">
        <template #title>
          <el-icon><Connection /></el-icon>
          <span>委员会管理</span>
        </template>
        <el-menu-item index="/committees" v-if="auth.hasPerm('committee:read')">委员会列表</el-menu-item>
      </el-sub-menu>

      <!-- 满意度调查 -->
      <el-sub-menu index="surveys">
        <template #title>
          <el-icon><ChatLineSquare /></el-icon>
          <span>满意度调查</span>
        </template>
        <el-menu-item index="/surveys" v-if="auth.hasPerm('survey:read')">调查问卷</el-menu-item>
      </el-sub-menu>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import {
  User, Setting, Notebook, FirstAidKit, TrendCharts, Warning, Star, ChatDotRound,
  BellFilled, DocumentChecked, Share, VideoPlay, Rank, Lightning, Connection, ChatLineSquare,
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
  if (path.startsWith('/physicians') || path.startsWith('/departments') || path.startsWith('/credentials') || path.startsWith('/schedules')) openKeys.value.push('medical-supervision')
  if (path.startsWith('/ward-rounds') || path.startsWith('/drug-usage')) openKeys.value.push('quality-control')
  if (path.startsWith('/qc-alerts') || path.startsWith('/incidents')) openKeys.value.push('warnings')
  if (path.startsWith('/med-admin') || path.startsWith('/supervisions') || path.startsWith('/consultations') || path.startsWith('/surgery-reports')) openKeys.value.push('med-admin')
  if (path.startsWith('/system')) openKeys.value.push('system')
  if (path.startsWith('/virtues') || path.startsWith('/notices') || path.startsWith('/policies')) openKeys.value.push('medical-business')
  if (path.startsWith('/complaints')) openKeys.value.push('complaints')
  if (path.startsWith('/core-systems')) openKeys.value.push('core-systems')
  if (path.startsWith('/mdt')) openKeys.value.push('mdt')
  if (path.startsWith('/training')) openKeys.value.push('training')
  if (path.startsWith('/risks')) openKeys.value.push('risks')
  if (path.startsWith('/assessments')) openKeys.value.push('assessments')
  if (path.startsWith('/new-tech')) openKeys.value.push('new-tech')
  if (path.startsWith('/committees')) openKeys.value.push('committees')
  if (path.startsWith('/surveys')) openKeys.value.push('surveys')
}

function handleSelect(index: string) { router.push(index) }
function handleOpen() { updateOpenKeys() }
function handleClose() { updateOpenKeys() }

import { watch } from 'vue'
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
