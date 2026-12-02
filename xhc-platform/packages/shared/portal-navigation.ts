import type {Router, RouteLocationNormalized} from 'vue-router'
import {api} from './api'
import type {User} from './auth'

type PortalLayout = {id:string;configuration:any}
type PortalTransition = {actor:string;requested:string;layout?:PortalLayout;error?:unknown}
const transitions=new WeakMap<object,PortalTransition>()

export function readPortalLayout(requested:string,signal:AbortSignal){
 return api<PortalLayout>('/portal/layout'+(requested?'?portalId='+encodeURIComponent(requested):''),{signal})
}

export function readMenuEntry(menu:string,signal:AbortSignal){
 return api<PortalLayout>('/portal/entry?menuId='+encodeURIComponent(menu),{signal})
}

function destination(route:RouteLocationNormalized,user:User,mobile:boolean){
 if(!user.permissions.includes('portals:read'))return
 if(mobile){
  if(!route.meta.workbench||route.query.view)return
  return user.applications?.find(a=>a.path===route.path&&a.mode==='WORKBENCH'&&a.availability!=='PREPARING')?.portalId||undefined
 }
 const menu=user.menus.find(m=>m.path===route.path)
 if(menu&&user.desktopPortals&&menu.id in user.desktopPortals)return user.desktopPortals[menu.id]||undefined
 if(route.meta.menuEntry){
  return menu?'menu:'+menu.id:undefined
 }
 if(route.path==='/')return String(route.query.portal||'')
 if(route.params.portalId)return String(route.params.portalId)
}

// Layout and route authorization can run concurrently. Consume a response only
// for this navigation and the same authorized user snapshot.
export function installPortalNavigation(router:Router,currentUser:()=>User|null,mobile=false){
 let active:AbortController|undefined
 router.beforeEach((to,from)=>{
  active?.abort()
  const user=currentUser()
  if(to.meta.workbench||to.meta.menuEntry){
   // Start code downloads while the server resolves the destination. Business data
   // still comes from the authorized layout and each widget's scoped endpoint.
   void import('./PortalExtraWidget.vue').catch(()=>{})
   void import('./PortalAnalytics.vue').catch(()=>{})
   if(!mobile)void import('./PortalDesktopBoard.vue').catch(()=>{})
  }
  if(!user)return
  const requested=destination(to,user,mobile)
  if(requested===undefined||(from.path===to.path&&requested===destination(from,user,mobile)))return
  const controller=new AbortController()
  active=controller
  const read=requested.startsWith('menu:')?readMenuEntry(requested.slice(5),controller.signal):readPortalLayout(requested,controller.signal)
  const pending=read.then(layout=>({actor:user.username,requested,layout}),error=>({actor:user.username,requested,error}))
  preparations.set(to.meta,{user,pending,controller})
 })
 router.beforeResolve(async to=>{
  const job=preparations.get(to.meta)
  if(!job)return
  preparations.delete(to.meta)
  if(currentUser()!==job.user){job.controller.abort();return}
  const result=await job.pending
  if(!job.controller.signal.aborted&&currentUser()===job.user)transitions.set(to.meta,result)
 })
 router.afterEach((to,_,failure)=>{
  const job=preparations.get(to.meta)
  if(failure&&job){job.controller.abort();preparations.delete(to.meta)}
 })
}
const preparations=new WeakMap<object,{user:User;controller:AbortController;pending:Promise<PortalTransition>}>()

export function takePortalTransition(meta:object,actor:string|undefined,requested:string){
 const entry=transitions.get(meta)
 transitions.delete(meta)
 return entry?.actor===actor&&entry?.requested===requested?entry:undefined
}
