/**
 * 全局搜索组件
 * 设计稿第5轮 §五
 */
<template>
  <div class="global-search">
    <el-dialog
      v-model="visible"
      :title="`全局搜索 - ${keyword || '请输入关键词'}`"
      width="800px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="search-box">
        <el-input
          v-model="keyword"
          placeholder="搜索医师/科室/制度文档..."
          size="large"
          clearable
          @input="handleInput"
          @keydown.enter="doSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
          <template #append>
            <el-button @click="doSearch">搜索</el-button>
          </template>
        </el-input>
      </div>

      <div v-if="loading" class="search-loading">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>搜索中...</span>
      </div>

      <div v-else-if="result && result.total > 0" class="search-results">
        <!-- 医师结果 -->
        <div v-if="result.results.physicians.length" class="result-section">
          <div class="section-title">
            <el-icon><User /></el-icon>
            <span>医师 ({{ result.results.physicians.length }})</span>
          </div>
          <div class="result-list">
            <div
              v-for="item in result.results.physicians"
              :key="item.id"
              class="result-item"
              @click="goTo(item.link)"
            >
              <el-icon color="#1A73E8"><User /></el-icon>
              <div class="item-info">
                <div class="item-name">{{ item.name }}</div>
                <div class="item-sub">{{ item.code }} · {{ item.dept_name }} {{ item.title_level }}</div>
              </div>
              <el-tag size="small" :type="item.status === 1 ? 'success' : 'info'">
                {{ item.status === 1 ? '在职' : '离职' }}
              </el-tag>
            </div>
          </div>
        </div>

        <!-- 科室结果 -->
        <div v-if="result.results.departments.length" class="result-section">
          <div class="section-title">
            <el-icon><OfficeBuilding /></el-icon>
            <span>科室 ({{ result.results.departments.length }})</span>
          </div>
          <div class="result-list">
            <div
              v-for="item in result.results.departments"
              :key="item.id"
              class="result-item"
              @click="goTo(item.link)"
            >
              <el-icon color="#00A870"><OfficeBuilding /></el-icon>
              <div class="item-info">
                <div class="item-name">{{ item.dept_name }}</div>
                <div class="item-sub">{{ item.dept_code }} · {{ item.category }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- 制度文档结果 -->
        <div v-if="result.results.policies.length" class="result-section">
          <div class="section-title">
            <el-icon><Document /></el-icon>
            <span>制度文档 ({{ result.results.policies.length }})</span>
          </div>
          <div class="result-list">
            <div
              v-for="item in result.results.policies"
              :key="item.id"
              class="result-item"
              @click="goTo(item.link)"
            >
              <el-icon color="#FAAD14"><Document /></el-icon>
              <div class="item-info">
                <div class="item-name">{{ item.title }}</div>
                <div class="item-sub">{{ item.doc_no }} · 版本 {{ item.version }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-else class="search-empty">
        <el-empty description="未找到匹配结果" :image-size="80" />
      </div>

      <template #footer>
        <el-button @click="visible = false">关闭</el-button>
        <span class="search-hint">按 Enter 快速搜索</span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { globalSearch, type SearchResult } from '@/api/dashboard'
import { ElMessage } from 'element-plus'

const router = useRouter()
const visible = ref(false)
const keyword = ref('')
const loading = ref(false)
const result = ref<SearchResult | null>(null)
let searchTimer: ReturnType<typeof setTimeout> | null = null

// 打开搜索框
function open() {
  visible.value = true
  keyword.value = ''
  result.value = null
}

// 关闭搜索框
function close() {
  visible.value = false
}

// 跳转页面
function goTo(link: string) {
  close()
  router.push(link)
}

// 输入事件（防抖搜索）
function handleInput() {
  if (searchTimer) clearTimeout(searchTimer)
  if (!keyword.value.trim()) {
    result.value = null
    return
  }
  searchTimer = setTimeout(doSearch, 300)
}

// 执行搜索
async function doSearch() {
  const kw = keyword.value.trim()
  if (!kw) return
  loading.value = true
  try {
    const res: any = await globalSearch({ keyword: kw, limit: 10 })
    result.value = res?.data || null
  } catch {
    ElMessage.error('搜索失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

// 暴露给父组件
defineExpose({ open, close })
</script>

<style scoped>
.search-box {
  margin-bottom: 16px;
}
.search-loading,
.search-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 40px 0;
  color: var(--text-secondary);
}
.search-results {
  max-height: 480px;
  overflow-y: auto;
}
.result-section {
  margin-bottom: 16px;
}
.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  padding-bottom: 8px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 8px;
}
.result-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.result-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.15s;
}
.result-item:hover {
  background: var(--bg-hover);
}
.item-info {
  flex: 1;
  min-width: 0;
}
.item-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.item-sub {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}
.search-hint {
  font-size: 12px;
  color: var(--text-secondary);
  margin-left: 8px;
}
</style>
