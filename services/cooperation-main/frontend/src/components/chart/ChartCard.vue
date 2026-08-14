<template>
  <el-card class="chart-card" shadow="never" :body-style="{ padding: '0' }">
    <template v-if="title" #header>
      <div class="card-header">
        <span class="card-title">{{ title }}</span>
        <div class="card-extra"><slot name="extra" /></div>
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

watch(() => props.option, (opt) => {
  if (opt && chart) chart.setOption(opt, true)
}, { immediate: true })

defineExpose({
  setOption(option: echarts.EChartsOption, notMerge?: boolean) { chart?.setOption(option, notMerge) },
  resize() { chart?.resize() },
})

const handleResize = () => chart?.resize()

onMounted(() => { initChart(); window.addEventListener('resize', handleResize) })
onUnmounted(() => { window.removeEventListener('resize', handleResize); chart?.dispose() })
</script>

<style scoped>
.chart-card {
  border: 1px solid var(--border-subtle) !important;
  border-radius: var(--radius-md) !important;
  box-shadow: var(--shadow-card) !important;
  transition: all .3s cubic-bezier(.16,1,.3,1);
  overflow: hidden;
}
.chart-card:hover {
  box-shadow: var(--shadow-card-hover) !important;
  transform: translateY(-2px);
}
.card-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 14px 18px; border-bottom: 1px solid var(--border-subtle);
}
.card-title { font-size: 14px; font-weight: 600; color: var(--text-primary); }
.card-extra { float: right; }
.chart-body { position: relative; }
.chart { width: 100%; height: 100%; }
</style>
