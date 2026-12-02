import {managementPages} from './management'
import {menuDescendants} from './menu-tree'
import { computed, ref } from 'vue'
import type { Pinia } from 'pinia'
import {isNavigationFailure, NavigationFailureType, type Router, type RouteLocationNormalized} from 'vue-router'
import { useAuth } from './auth'
export const pendingNavigation=ref('')

export const adminPagePermission:Record<string,string> = Object.fromEntries(managementPages.filter(p=>p.adminPath).map(p=>[p.adminPath,p.permissions[0]!]))
export function canAdminPage(path:string,can:(permission:string)=>boolean){return path==='/no-access'||managementPages.some(p=>p.adminPath===path&&p.permissions.some(can))}
export function useMenuAccess() {
  const auth=useAuth()
  const menus=computed(()=>auth.user?.menus||[])
  const tops=computed(()=>menus.value.filter(m=>m.kind==='TOP_MENU'))
  const firstPath=computed(()=>tops.value.length?target(tops.value[0]!.id):'/no-access')
  function target(id:string) {return menus.value.find(m=>m.id===id)?.path||menuDescendants(menus.value,id).find(m=>m.path)?.path||'/no-access'}
  return {menus,tops,firstPath,target}
}
/** Route changes and window focus refresh navigation; backend checks never depend on these UI checks. */
export function installAccess(router:Router,pinia:Pinia,admin=false) {
  const auth=useAuth(pinia)
  let sequence=0,controller:AbortController|undefined,pendingRoute:RouteLocationNormalized|undefined
  router.beforeEach(async (to,from)=>{
    pendingRoute=to
    const n=++sequence;controller?.abort();controller=new AbortController();pendingNavigation.value=to.path===from.path&&/^\/(ledger|model-view)\//.test(to.path)&&!to.query.record&&!from.query.record?'':to.path
    const target=await auth.navigate(to.path,admin,controller.signal)
    if(n!==sequence||target===false)return false
    // The root landing fallback still uses only the newly authorized menu metadata.
    if(!admin&&to.path==='/'&&target==='/no-access') {
      const top=auth.user?.menus.find(m=>m.kind==='TOP_MENU')
      return top?.path||menuDescendants(auth.user?.menus||[],top?.id||'').find(m=>m.path)?.path||target
    }
    return target===to.path?true:target
  })
  router.afterEach((to,from,failure)=>{
    // Returning to the current page skips beforeEach. Cancel the superseded check
    // and release that page immediately, even when the network is slow.
    if(pendingRoute && isNavigationFailure(failure,NavigationFailureType.duplicated) && to.fullPath===from.fullPath){
      sequence++
      controller?.abort()
    }else if(pendingRoute!==to)return
    pendingRoute=undefined
    pendingNavigation.value=''
  })
  router.onError((_,to)=>{if(pendingRoute===to){pendingRoute=undefined;pendingNavigation.value=''}})
  window.addEventListener('focus',async()=>{
    if(!auth.user) return
    await auth.load()
    const path=router.currentRoute.value.path
    if(auth.user && path!=='/no-access' && (admin ? !canAdminPage(path,auth.can) : !auth.canPath(path)))
      await router.replace('/no-access')
  })
}
