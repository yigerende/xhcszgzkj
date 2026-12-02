import './lan-uuid'
import '../../../packages/shared/mobile-touch.css'
import {installSystemThemePreview} from '../../../packages/shared/system-theme'
import {installTheme} from '../../../packages/shared/theme'
import '../../../packages/shared/interaction-motion.css'
import { installBranding } from '../../../packages/shared/branding'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import { Button, Cell, CellGroup, Empty, Field, Form, Loading, Popup, Search, Tag } from 'vant'
import 'vant/lib/index.css'
import './mobile.css'
import './business-mobile.css'
import '../../../packages/shared/scrollbars.css'
import App from './App.vue'
import {useAuth} from '../../../packages/shared/auth'
import {homePath} from './workbench'
import {installPortalNavigation} from '../../../packages/shared/portal-navigation'
import Home from './views/Home.vue'
import NoAccess from './views/NoAccess.vue'
import { configureSurface } from '../../../packages/shared/api'
import { installAccess } from '../../../packages/shared/access'
import { installActivity } from '../../../packages/shared/activity'

// The mobile client is an employee portal surface, not a new authorization domain.
configureSurface('portal',true)
const loadWorkbench=()=>import('./views/ModuleWorkbench.vue')
const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior: (to,from,saved) => saved || (to.fullPath===from.fullPath||(to.path===from.path&&/^\/(ledger|model-view)\//.test(to.path)&&!to.query.record&&!from.query.record)?false:window.scrollY===0?false:{top:0}),
  routes: [
    {path:'/documents',component:()=>import('./views/Documents.vue')},
    { path: '/manage/:page', component: () => import('./views/Management.vue') },
    { path: '/', component: Home },
    { path: '/requests', component: () => import('./views/Requests.vue') },
    { path: '/requests/tasks', component: () => import('./views/Requests.vue') }, { path: '/requests/handled', component: () => import('./views/Requests.vue') },
    { path: '/requests/new', component: () => import('./views/NewRequest.vue') },
    { path: '/notices', component: () => import('./views/Notices.vue') },
  { path: '/calendar', component: () => import('./views/Calendar.vue') },
  { path: '/delegations', component: () => import('./views/Delegations.vue') },
  { path: '/messages', component: () => import('./views/Messages.vue') },
    { path: '/applications', component: () => import('./views/Applications.vue') },
    { path: '/crm/:section(overview|analytics)', component:()=>import('./views/Crm.vue') },
  { path: '/crm/:section', component: () => import('./views/Crm.vue') },
  { path: '/records', component: () => import('./views/Records.vue') },
  { path: '/ledger/:modelId', component: () => import('./views/ConfiguredLedger.vue') },
  {path:'/portals/:portalId',component:Home},
  {path:'/model-view/:modelId/:viewId',component:()=>import('./views/ConfiguredWorkspace.vue')},
  { path: '/links/:id', component: () => import('../../../packages/shared/MenuLink.vue') },
    { path: '/assistant', component: () => import('../../../packages/shared/assistant/Launch.vue'), props:{mobile:true} },
    { path: '/knowledge', component: () => import('./views/Pending.vue') },
    { path: '/workspace/:id', component:loadWorkbench },
    { path: '/modules/:id', meta:{workbench:true}, component:loadWorkbench },
    { path: '/no-access', component: NoAccess },
    { path: '/:pathMatch(.*)*', redirect: '/no-access' },
  ],
})
installTheme()
installBranding()
const pinia = createPinia()
router.beforeEach(to=>{if(to.meta.workbench)void loadWorkbench().catch(()=>{})})
installPortalNavigation(router,()=>useAuth(pinia).user,true)
installAccess(router, pinia)
router.beforeEach(to=>{
  const user=useAuth(pinia).user
  if(!user)return true
  const alias=to.path==='/'&&to.query.portal?'/portals/'+String(to.query.portal):to.path
  const desk=user.mobileDeskRoutes?.[alias]
  if(desk)return {path:desk,query:{...to.query,portal:undefined},replace:true}
  if(to.path==='/'||to.path.startsWith('/portals/'))return {path:homePath(user),replace:true}
  return true
})
installActivity(router, pinia)
installSystemThemePreview(router,pinia)
const app = createApp(App).use(pinia).use(router)
for (const component of [Button, Cell, CellGroup, Empty, Field, Form, Loading, Popup, Search, Tag]) app.use(component)
app.mount('#app')
