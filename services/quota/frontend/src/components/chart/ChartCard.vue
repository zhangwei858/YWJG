<template>
  <el-card class="chart-card" shadow="never" :body-style="{ padding: '12px 16px' }">
    <template #header>
      <div class="chart-card-title">
        <span>{{ title }}</span>
        <div class="chart-card-extra"><slot name="extra" /></div>
      </div>
    </template>
    <div v-loading="loading" class="chart-body" :style="{ height: height + 'px' }">
      <div ref="chartRef" class="chart" />
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted, type PropType } from 'vue'
import * as echarts from 'echarts'

const props = withDefaults(defineProps<{
  title: string
  height?: number
  loading?: boolean
  option?: echarts.EChartsOption
}>(), {
  height: 320,
  loading: false,
  option: undefined,
})

const chartRef = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

function initChart() {
  if (!chartRef.value) return
  chart = echarts.init(chartRef.value)
}

// watch option prop 变化 → setOption
watch(() => props.option, (opt) => {
  if (opt && chart) {
    chart.setOption(opt, true)
  }
}, { immediate: true })

// 暴露方法供调用方动态操作
defineExpose({
  setOption(option: echarts.EChartsOption, notMerge?: boolean) {
    chart?.setOption(option, notMerge)
  },
  resize() {
    chart?.resize()
  },
})

const handleResize = () => chart?.resize()

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<style scoped>
.chart-card {
  border: none !important;
  border-radius: var(--radius-md) !important;
  box-shadow: var(--shadow-sm) !important;
  transition: all 0.35s cubic-bezier(0.16, 1, 0.3, 1);
  overflow: hidden;
}
.chart-card:hover {
  box-shadow: var(--shadow-md) !important;
  transform: translateY(-2px);
}
.chart-card .el-card__header {
  border-bottom: 1px solid #f1f5f9;
  padding: 12px 16px;
}
.chart-card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}
.chart-card-extra {
  float: right;
}
.chart-body {
  position: relative;
}
.chart {
  width: 100%;
  height: 100%;
}
</style>
