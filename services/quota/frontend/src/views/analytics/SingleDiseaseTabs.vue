<template>
  <div class="single-disease-tabs">
    <!-- 两个单病种口径合并为单入口：院内单病种（40 组目录） / HQMS 单病种（10 组官方目录） -->
    <el-tabs v-model="active" class="sd-tabs" @tab-change="syncTab">
      <el-tab-pane label="院内单病种" name="inhouse">
        <SingleDisease v-if="active === 'inhouse'" />
      </el-tab-pane>
      <el-tab-pane label="HQMS单病种" name="hqms">
        <HqmsSingleDisease v-if="active === 'hqms'" />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SingleDisease from './SingleDisease.vue'
import HqmsSingleDisease from './HqmsSingleDisease.vue'

const route = useRoute()
const router = useRouter()
const active = ref(route.query.tab === 'hqms' ? 'hqms' : 'inhouse')

function syncTab(name: string | number) {
  router.replace({ query: { ...route.query, tab: String(name) } })
}
</script>

<style scoped>
.sd-tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
}
</style>
