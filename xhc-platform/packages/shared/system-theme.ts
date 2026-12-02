import {ref,computed,nextTick} from 'vue'
import type {Pinia} from 'pinia'
import type {Router} from 'vue-router'
import {useAuth} from './auth'
import {setThemePreview} from './theme'
import {portalThemeSuite,type PortalThemeSuite} from './portal-themes'
import './system-theme-suites.css'
import './operations-suite.css'
const stored=ref<PortalThemeSuite>('current'),preview=ref<PortalThemeSuite|null>(null)
export const systemThemeSuite=computed(()=>preview.value??stored.value)
function render(){document.documentElement.dataset.systemSuite=systemThemeSuite.value}
export function applySystemTheme(value:unknown){stored.value=portalThemeSuite(value);render();try{localStorage.setItem('xhc_system_suite',stored.value)}catch{/* Optional display cache only. */}}
export function installSystemTheme(){try{stored.value=portalThemeSuite(localStorage.getItem('xhc_system_suite'))}catch{}render()}
/** Read-only iframe preview; never writes a system preference or changes authorization. */
export function installSystemThemePreview(router:Router,pinia:Pinia){
 const auth=useAuth(pinia)
 const update=()=>{
  const route=router.currentRoute.value,choice=route.query.systemThemePreview
  const allowed=window.parent!==window&&auth.can('platform:read')&&['current','clarity','operations'].includes(String(choice))
  preview.value=allowed?portalThemeSuite(choice):null;render()
  setThemePreview(allowed?(route.query.themeAppearance==='dark'?'dark':'light'):null)
  const root=document.getElementById('app');if(root)root.inert=allowed
  document.documentElement.toggleAttribute('data-system-preview',allowed)
  if(allowed)void nextTick(()=>{const app=document.getElementById('app');if(app)app.inert=true;window.parent.postMessage({type:'xhc-system-theme-preview-ready'},'*')})
 }
 router.afterEach(update)
}
