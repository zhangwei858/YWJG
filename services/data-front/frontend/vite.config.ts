import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

// Vite 配置：data-front 前端，开发服务器代理到 data-front 后端 8007
export default defineConfig({
  plugins: [vue()],
  // 部署子路径：生产统一网关下构建时传 VITE_BASE=/datafront/（默认 '/' 适用开发/独立部署）
  base: process.env.VITE_BASE || '/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3007,
    host: '0.0.0.0',
    proxy: {
      '/api': {
        target: 'http://localhost:8007',
        changeOrigin: true,
      },
    },
  },
})
