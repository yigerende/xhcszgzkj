import {loadSystemAddresses} from './system-addresses'
import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import { api, ApiError, refreshCsrf, requestProblem } from './api'
export interface Menu { id:string; name:string; kind:'TOP_MENU'|'SIDE_MENU'; parentId:string|null; path:string|null; icon:string; sortOrder:number; pageKey:string|null; description:string; displayArea?:'NAVIGATION'|'HEADER'|'HIDDEN' }
export interface MobileApplication { primaryPosition?:boolean; employee?:boolean; todoLabel?:string; categoryId?:string; todoWidgets?:string[]; menus?:Menu[]; availability?:'AVAILABLE'|'PREPARING'; availabilityNote?:string; id:string; name:string; description:string; icon:string; menuId:string; path:string; mode:string; portalId?:string; targetPath?:string; sortOrder:number }
export interface User { desktopPortals?:Record<string,string>; mobileHomePath?:string; mobileDeskRoutes?:Record<string,string>; applications?:MobileApplication[]; username: string; displayName: string; orgId: string; securityLevel:number; permissions: string[]; menus:Menu[] }
export const useAuth = defineStore('auth', () => {
  const user = shallowRef<User | null>(null)
  let revision=''
  let session=0
  function acceptUser(next:User,nextRevision=''){
    if(requestProblem.value?.kind==='session')requestProblem.value=null
    revision=nextRevision
    user.value=next
  }
  const ready = ref(false)
  const error = ref('')
  // Index only the current server-authorized snapshot. Replacement or revocation
  // invalidates these computed sets; every navigation still calls the backend.
  const permissions = computed(() => new Set(user.value?.permissions || []))
  const paths = computed(() => new Set([...(user.value?.menus.map(m=>m.path)||[]),...(user.value?.applications?.map(a=>a.path)||[])]))
  const can = (permission:string) => permissions.value.has(permission)
  const canPath = (path:string) => paths.value.has(path.split('?')[0]!)
  async function load() {
    error.value = ''
    const current=session
    try { const next=await api<User>('/auth/me'); if(current===session){acceptUser(next);void loadSystemAddresses(true)} }
    catch (e) { if (!(e instanceof ApiError && e.status === 401)) error.value = '无法连接业务服务，请检查服务是否已启动' }
    finally { ready.value = true }
  }
  // No cross-request permission cache: every navigation obtains a new server decision.
  async function navigate(path:string,admin:boolean,signal:AbortSignal) {
    error.value=''
    const current=session
    const endpoint='/auth/navigation?'+new URLSearchParams({path,admin:String(admin)})
    try {
      const result=await api<{user?:User;target:string;revision?:string}>(endpoint,{signal,headers:{'X-Menu-Revision':user.value&&revision?revision:'full'}})
      if(signal.aborted||current!==session)return false
      if(result.user)acceptUser(result.user,result.revision)
      else if(!user.value||revision!==result.revision){
        const fresh=await api<{user:User;target:string}>(endpoint,{signal})
        if(signal.aborted||current!==session)return false
        acceptUser(fresh.user)
        return fresh.target
      }
      void loadSystemAddresses()
      return result.target
    }
    catch(e){if(signal.aborted||current!==session)return false;if(e instanceof ApiError&&e.status===403&&e.body?.user){acceptUser(e.body.user);return '/no-access'}if(!(e instanceof ApiError&&e.status===401))error.value='无法连接业务服务，请重试';return user.value?false:path}
    finally {if(!signal.aborted)ready.value=true}
  }
  async function login(username: string, password: string) {
    session++
    revision=''
    await refreshCsrf()
    await api('/auth/login', { method: 'POST', body: new URLSearchParams({ username, password }) })
    await refreshCsrf()
    await load()
  }
  async function logout() { await (await import('./activity')).flushActivityBeforeLogout(); await api('/auth/logout', { method: 'POST' }); session++;revision='';user.value = null; await refreshCsrf() }
  return { user, ready, error, load, navigate, login, logout, can, canPath }
})
