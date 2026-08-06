<template>
  <div class="empty-state flex-center" :style="{ padding: padding }">
    <el-empty :description="description" :image-size="imageSize" />
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    description?: string
    padding?: string
    imageSize?: number
  }>(),
  {
    description: '暂无数据',
    padding: '40px 0',
    imageSize: 100,
  },
)
</script>

<style scoped></style>
