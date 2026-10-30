import { initSSOLogin } from '@/utils/sso-init'
import { createApp, type Component } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import App from './App.vue'
import router from './router'
import './styles/global.css'

const app = createApp(App)

// 注册 Element Plus 图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component as Component)
}

app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })

// 注册自定义图标组件
import BugIcon from '@/components/icons/BugIcon.vue'
import CrownIcon from '@/components/icons/CrownIcon.vue'
import TestTubeIcon from '@/components/icons/TestTubeIcon.vue'
import RadarIcon from '@/components/icons/RadarIcon.vue'
for (const [name, comp] of Object.entries({ BugIcon, CrownIcon, TestTubeIcon, RadarIcon })) {
  app.component(name, comp as Component)
}

initSSOLogin()
app.mount('#app')
