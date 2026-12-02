import {installSystemThemePreview} from '../../../packages/shared/system-theme'
import {installTheme} from '../../../packages/shared/theme'
import '../../../packages/shared/interaction-motion.css'
import { installBranding } from '../../../packages/shared/branding'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import '../../../packages/shared/style.css'
import '../../../packages/shared/scrollbars.css'
import App from './App.vue'
import NoAccess from '../../../packages/shared/NoAccess.vue'
import { configureSurface } from '../../../packages/shared/api'
import { installActivity } from '../../../packages/shared/activity'
import { installAccess } from '../../../packages/shared/access'
configureSurface('admin')
const router = createRouter({ history: createWebHistory(), routes: [
  {path:'/documents',component:()=>import('./views/Documents.vue'),meta:{title:'文档管理'}},
  {path:'/',component:()=>import('./views/Overview.vue'),meta:{title:'管理总览',standaloneView:'system-plan'}},
  {path:'/crm',component:()=>import('./views/Crm.vue'),meta:{title:'CRM 管理'}},
  {path:'/notices',component:()=>import('./views/Notices.vue'),meta:{title:'公告管理'}},
  {path:'/flow-operations',component:()=>import('./views/FlowOperations.vue'),meta:{title:'流程运营'}},
  {path:'/mobile-applications',component:()=>import('./views/MobileApplications.vue'),meta:{title:'移动应用管理'}},
  {path:'/feishu',component:()=>import('./views/Feishu.vue'),meta:{title:'飞书集成'}},
  {path:'/mobile-preview',component:()=>import('./views/MobilePreview.vue'),meta:{title:'移动端预览'}},
  {path:'/system-themes',component:()=>import('./views/SystemThemes.vue'),meta:{title:'系统主题套装'}},
  {path:'/portal-themes',redirect:'/system-themes'},
  {path:'/portals',component:()=>import('./views/Portals.vue'),meta:{title:'门户配置'}},
  {path:'/navigation',component:()=>import('./views/Navigation.vue'),meta:{title:'应用与菜单'}},
  {path:'/browsers',component:()=>import('./views/Browsers.vue'),meta:{title:'浏览框管理'}},
  {path:'/messages',component:()=>import('./views/Messages.vue'),meta:{title:'消息中心管理'}},
  {path:'/ledgers',component:()=>import('./views/Ledgers.vue'),meta:{title:'台账管理'}},
  {path:'/models',component:()=>import('./views/Models.vue'),meta:{title:'建模管理'}},
  {path:'/integrations',component:()=>import('./views/Integrations.vue'),meta:{title:'集成与连接'}},
  {path:'/settings',component:()=>import('./views/Settings.vue'),meta:{title:'基础设置'}},
  {path:'/organization',component:()=>import('./views/Organization.vue'),meta:{title:'组织与人员'}},
  {path:'/permissions',component:()=>import('./views/Permissions.vue'),meta:{title:'角色与权限'}},
  {path:'/forms',component:()=>import('./views/Forms.vue'),meta:{title:'表单设计'}},
  {path:'/workflows',component:()=>import('./views/Workflows.vue'),meta:{title:'流程管理',standaloneViews:['flow-preview','flow-test']}},
  {path:'/agent',component:()=>import('./views/Agent.vue'),meta:{title:'Agent 管理',standaloneViews:['plan','outcomes']}},
  {path:'/audit',component:()=>import('./views/Audit.vue'),meta:{title:'审计中心'}},
  {path:'/no-access',component:NoAccess,meta:{title:'访问受限'}},
  {path:'/:pathMatch(.*)*',redirect:'/'},
] })
installTheme()
installBranding()
const pinia = createPinia()
installAccess(router, pinia, true)
installActivity(router, pinia)
installSystemThemePreview(router,pinia)
createApp(App).use(pinia).use(router).use(ElementPlus,{locale:zhCn}).mount('#app')
