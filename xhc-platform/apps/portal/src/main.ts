import ConfiguredLanding from '../../../packages/shared/ConfiguredLanding.vue'
import {defineAsyncComponent as lazyLanding} from 'vue'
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
import {installPortalNavigation} from '../../../packages/shared/portal-navigation'
import {useAuth} from '../../../packages/shared/auth'
import { installAccess } from '../../../packages/shared/access'
import { managementRoutes } from '../../../packages/shared/management-routes'
configureSurface('portal')
import PortalDashboard from '../../../packages/shared/PortalDashboard.vue'
import Requests from './views/Requests.vue'
import Assistant from './views/Assistant.vue'
const router = createRouter({ history: createWebHistory(), routes: [
  ...managementRoutes,
  {path:'/documents',component:()=>import('./views/Documents.vue')},
  { path: '/', component: PortalDashboard, props: {sidebarNavigation:true} }, { path: '/requests', component: Requests },
  { path: '/requests/tasks', component: Requests }, { path: '/requests/handled', component: Requests }, { path: '/requests/new', component: Requests },
  { path: '/no-access', component: NoAccess },
  { path: '/assistant', component: Assistant }, { path: '/:pathMatch(.*)*', redirect: '/' },
  { path: '/notices', component: () => import('./views/Notices.vue') },
  { path: '/calendar', component: () => import('./views/Calendar.vue') },
  { path: '/delegations', component: () => import('./views/Delegations.vue') },
  { path: '/messages', component: () => import('./views/Messages.vue') },
    { path: '/applications', component: () => import('./views/Applications.vue') },
  { path: '/crm/:section(overview|analytics)', component:ConfiguredLanding,meta:{menuEntry:true},props:{fallback:lazyLanding(()=>import('./views/Crm.vue')),mobile:false} },
  { path: '/crm/:section', component: () => import('./views/Crm.vue') },
  { path: '/records', component: () => import('./views/Records.vue') },
  { path: '/ledger/:modelId', component: () => import('./views/ConfiguredLedger.vue') },
  {path:'/portals/:portalId',component:PortalDashboard,props:{sidebarNavigation:true}},
  {path:'/model-view/:modelId/:viewId',component:()=>import('./views/ConfiguredWorkspace.vue')},
  { path: '/links/:id', component: () => import('../../../packages/shared/MenuLink.vue') },
  { path: '/knowledge', component: () => import('./views/Knowledge.vue') },
  { path: '/workspace/:id', component:ConfiguredLanding,meta:{menuEntry:true},props:{fallback:lazyLanding(()=>import('./views/Workspace.vue')),mobile:false} },
] })
installTheme()
installBranding()
const pinia = createPinia()
installPortalNavigation(router,()=>useAuth(pinia).user)
installAccess(router, pinia)
installActivity(router, pinia)
installSystemThemePreview(router,pinia)
createApp(App).use(pinia).use(router).use(ElementPlus, { locale: zhCn }).mount('#app')
