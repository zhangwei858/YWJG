<template>
  <div class="sidebar-wrapper">
    <div class="logo">
      <el-icon size="22" color="#818cf8"><FirstAidKit /></el-icon>
      <span v-show="!collapsed" class="logo-text">医务监管系统</span>
    </div>
    <el-menu
      :default-active="activeMenu"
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
      <!-- 医务管理 -->
      <el-sub-menu index="med-admin">
        <template #title>
          <el-icon><Setting /></el-icon>
          <span>医务管理</span>
        </template>
        <el-menu-item index="/medical-admin/med-admin" v-if="auth.hasPerm('med_admin:read')">医务管理</el-menu-item>
        <el-menu-item index="/medical-admin/supervisions" v-if="auth.hasPerm('supervision:read')">督导检查</el-menu-item>
        <el-menu-item index="/medical-admin/consultations" v-if="auth.hasPerm('t_admin_consult:read')">会诊管理</el-menu-item>
        <el-menu-item index="/medical-admin/surgery-reports" v-if="auth.hasPerm('surgery:read')">重大手术</el-menu-item>
        <el-menu-item index="/medical-admin/core-systems" v-if="auth.hasPerm('core_system:read')">核心制度</el-menu-item>
      </el-sub-menu>

      <!-- 医务人员与机构 -->
      <el-sub-menu index="personnel">
        <template #title>
          <el-icon><User /></el-icon>
          <span>医务人员与机构</span>
        </template>
        <el-menu-item index="/medical-admin/physicians" v-if="auth.hasPerm('t_admin_physician:read')">医师档案</el-menu-item>
        <el-menu-item index="/medical-admin/departments" v-if="auth.hasPerm('department:read')">科室管理</el-menu-item>
        <el-menu-item index="/medical-admin/credentials" v-if="auth.hasPerm('credential:read')">资质授权</el-menu-item>
        <el-menu-item index="/medical-admin/committees" v-if="auth.hasPerm('t_admin_committee:read')">委员会管理</el-menu-item>
      </el-sub-menu>

      <!-- 考核与教培管理 -->
      <el-sub-menu index="assessment-training">
        <template #title>
          <el-icon><Rank /></el-icon>
          <span>考核与教培管理</span>
        </template>
        <el-menu-item index="/medical-admin/assessments" v-if="auth.hasPerm('assessment:read')">医师考核</el-menu-item>
        <el-menu-item index="/medical-admin/virtues" v-if="auth.hasPerm('virtue:read')">医德医风</el-menu-item>
        <el-menu-item index="/medical-admin/training/courses" v-if="auth.hasPerm('training:read')">培训课程</el-menu-item>
        <el-menu-item index="/medical-admin/training/exams" v-if="auth.hasPerm('training:read')">考试管理</el-menu-item>
        <el-menu-item index="/medical-admin/training/scores" v-if="auth.hasPerm('training:read')">成绩统计</el-menu-item>
      </el-sub-menu>

      <!-- 院务与日常办公 -->
      <el-sub-menu index="daily-office">
        <template #title>
          <el-icon><Notebook /></el-icon>
          <span>院务与日常办公</span>
        </template>
        <el-menu-item index="/medical-admin/schedules" v-if="auth.hasPerm('t_admin_schedule:read')">排班管理</el-menu-item>
        <el-menu-item index="/medical-admin/notices" v-if="auth.hasPerm('t_admin_notice:read')">通知公告</el-menu-item>
        <el-menu-item index="/medical-admin/policies" v-if="auth.hasPerm('policy:read')">制度体系</el-menu-item>
        <el-menu-item index="/medical-admin/surveys" v-if="auth.hasPerm('survey:read')">满意度调查</el-menu-item>
      </el-sub-menu>
    </el-menu>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/stores/user'
import { FirstAidKit, User, Rank, Notebook, Setting } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const userStore = useUserStore()
const collapsed = computed(() => userStore.sidebarCollapsed)
// 菜单分组默认全部展开
const openKeys = ref<string[]>(['med-admin', 'personnel', 'assessment-training', 'daily-office'])

// 菜单项 index 清单（与模板 el-menu-item 一致）
const menuIndexes = [
  '/medical-admin/med-admin',
  '/medical-admin/supervisions',
  '/medical-admin/consultations',
  '/medical-admin/surgery-reports',
  '/medical-admin/core-systems',
  '/medical-admin/physicians',
  '/medical-admin/departments',
  '/medical-admin/credentials',
  '/medical-admin/committees',
  '/medical-admin/assessments',
  '/medical-admin/virtues',
  '/medical-admin/training/courses',
  '/medical-admin/training/exams',
  '/medical-admin/training/scores',
  '/medical-admin/schedules',
  '/medical-admin/notices',
  '/medical-admin/policies',
  '/medical-admin/surveys',
]

// 当前激活菜单：path 精确或最长前缀匹配，hidden 详情/申请路由激活时高亮父级菜单项
const activeMenu = computed(() => {
  const path = route.path
  return (
    menuIndexes
      .filter((idx) => path === idx || path.startsWith(`${idx}/`))
      .sort((a, b) => b.length - a.length)[0] || path
  )
})

function handleSelect(index: string) { router.push(index) }
function handleOpen() {}
function handleClose() {}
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
:deep(.el-menu) { background-color: transparent !important; border: none !important; }
:deep(.el-menu-item), :deep(.el-sub-menu__title) {
  height: 44px !important; line-height: 44px !important;
  margin: 2px 8px !important; border-radius: 0 8px 8px 0 !important;
  font-size: 14px !important; font-weight: 500 !important;
  color: rgba(199,210,254,0.75) !important;
}
:deep(.el-menu-item .el-icon), :deep(.el-sub-menu__title .el-icon) {
  color: rgba(199,210,254,0.75) !important; font-size: 16px !important;
}
:deep(.el-menu-item:hover), :deep(.el-sub-menu__title:hover) {
  background: rgba(99,102,241,0.08) !important; color: #c7d2fe !important;
}
:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(99,102,241,0.30), rgba(99,102,241,0.05)) !important;
  border-left: 3px solid #818cf8 !important; color: #fff !important;
  box-shadow: 0 0 12px rgba(99,102,241,0.15) !important; font-weight: 600 !important;
}
:deep(.el-menu-item.is-active .el-icon) { color: #818cf8 !important; }
:deep(.el-menu--inline) { background-color: rgba(15,12,60,0.4) !important; }
:deep(.el-menu--inline .el-menu-item) {
  height: 38px !important; line-height: 38px !important;
  font-size: 13px !important; color: rgba(199,210,254,0.6) !important;
}
</style>
