import {ref,readonly} from 'vue'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './theme/dark.css'

export type Theme='light'|'dark'
const selected=ref<Theme>('light')
let installed=false,previewTheme:Theme|null=null
export function setThemePreview(value:Theme|null){previewTheme=value;apply(value??savedTheme())}
function savedTheme():Theme {
  if(previewTheme)return previewTheme
  try {
    const cookie=document.cookie.split('; ').find(x=>x.startsWith('xhc_theme='))?.slice(10)
    const value=cookie||localStorage.getItem('xhc_theme')
    return value==='dark'?'dark':'light'
  } catch {return 'light'}
}
function apply(theme:Theme){
  selected.value=theme
  document.documentElement.dataset.theme=theme
  document.documentElement.classList.toggle('dark',theme==='dark')
  document.documentElement.style.colorScheme=theme
}
export function setTheme(theme:Theme){
  apply(theme)
  // A host-only preference cookie also works across the local clients' ports.
  // It contains no identity or business data. No server polling is needed.
  try {document.cookie=`xhc_theme=${theme}; Path=/; Max-Age=31536000; SameSite=Lax`;localStorage.setItem('xhc_theme',theme)} catch { /* Session-only when storage is unavailable. */ }
}
export function installTheme(){
  if(installed)return
  installed=true;apply(savedTheme())
  window.addEventListener('storage',e=>{if(e.key==='xhc_theme')apply(savedTheme())})
  window.addEventListener('focus',()=>apply(savedTheme()))
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)apply(savedTheme())})
}
export const currentTheme=readonly(selected)
