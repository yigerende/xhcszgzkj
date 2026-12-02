import {installTheme} from '../theme'
import {installSystemThemePreview} from '../system-theme'
import {createApp} from 'vue'
import {createPinia} from 'pinia'
import {createRouter,createWebHistory} from 'vue-router'
import {configureSurface} from '../api'
import {installAccess} from '../access'
import {installActivity} from '../activity'
import {installBranding} from '../branding'
import ClientApp from './ClientApp.vue'
import Denied from './Denied.vue'
import './workbench.css'
import '../scrollbars.css'
export function mountAssistant(mobile:boolean){
 document.body.classList.add('assistant-client')
 installTheme()
 configureSurface('portal')
 const pinia=createPinia()
 const router=createRouter({history:createWebHistory(import.meta.env.BASE_URL),routes:[
  {path:'/',redirect:'/assistant'},
  {path:'/assistant',component:()=>import('./Workbench.vue'),props:{mobile}},
  {path:'/no-access',component:Denied,props:{mobile}},
  {path:'/:pathMatch(.*)*',redirect:'/no-access'}
 ]})
 installAccess(router,pinia);installActivity(router,pinia);installBranding()
 installSystemThemePreview(router,pinia)
 createApp(ClientApp,{mobile}).use(pinia).use(router).mount('#app')
}
