<script setup lang="ts">
import {computed,nextTick,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useAuth} from './auth'
import {adminGroups} from './catalog'
import {canAdminPage} from './access'
import {forgetListState} from './mobile-list-state'
import WorkspaceTabStrip from './WorkspaceTabStrip.vue'
import {workspaceCaption,workspacePageKey,closableTabs,type TabCloseMode} from './workspace-page'
const props=defineProps<{admin?:boolean;home:string;hideStrip?:boolean}>()
const router=useRouter(),route=useRoute(),auth=useAuth()
type Tab={id:string;path:string;url:string;title:string}
const tabs=ref<Tab[]>([]),strip=ref<InstanceType<typeof WorkspaceTabStrip>>()
let closing=false
const active=computed(()=>workspacePageKey(route))
const storage=computed(()=> 'xhc.open-pages.v1.'+(props.admin?'admin.':'employee.')+auth.user?.username)
function allowed(path:string){return path!=='/no-access'&&(props.admin?canAdminPage(path,auth.can):auth.canPath(path))}
function make(url:string):Tab|undefined {
 if(!url.startsWith('/')||url.startsWith('//'))return
 const dest=router.resolve(url)
 if(!allowed(dest.path))return
 const menu=auth.user?.menus.find(m=>m.path===dest.path)
 const portal=dest.path==='/'&&typeof dest.query.portal==='string'?dest.query.portal:''
 const portalMenu=portal?auth.user?.menus.find(m=>m.pageKey==='portal:'+portal):undefined
 const title=props.admin?adminGroups.flatMap(g=>g.items).find(m=>m.path===dest.path)?.name:portalMenu?.name||(portal?'部门门户':menu?.name)||auth.user?.applications?.find(a=>a.path===dest.path)?.name
 const id=workspacePageKey(dest)
 const detail=dest.query.record||dest.query.notice
 const fallback=detail?(detail==='new'?'新增记录':(title||'记录')+' · '+String(detail).slice(-6)):title
 const caption=workspaceCaption.value
 const resolved=caption?.actor===auth.user?.username&&caption?.id===id?caption?.title:undefined
 return {id,path:dest.path,url:dest.fullPath,title:resolved||tabs.value.find(t=>t.id===id)?.title||fallback||String(dest.meta.title||'工作台')}
}
function remember(){
 const current=make(route.fullPath)
 if(!current)return
 const index=tabs.value.findIndex(t=>t.id===current.id)
 if(index===-1)tabs.value.push(current);else tabs.value[index]=current
}
watch(storage,key=>{
 tabs.value=[]
 try{
  const saved=JSON.parse(sessionStorage.getItem(key)||'[]')
  if(Array.isArray(saved))for(const url of saved) {
   const tab=typeof url==='string'?make(url):undefined
   if(tab&&!tabs.value.some(t=>t.id===tab.id))tabs.value.push(tab)
  }
 }catch{}
 const home=make(props.home)
 if(home&&!tabs.value.some(t=>t.id===home.id))tabs.value.unshift(home)
 remember()
},{immediate:true})
watch(workspaceCaption,caption=>{
 if(caption?.actor!==auth.user?.username||!caption)return
 const tab=tabs.value.find(t=>t.id===caption.id)
 if(tab)tab.title=caption.title
})
watch(()=>[route.fullPath,auth.user],()=>{
 tabs.value=tabs.value.filter(t=>allowed(t.path)&&(t.id===active.value||router.resolve(t.id).query.record!=='new'));remember()
},{flush:'post'})
watch(tabs,()=>{try{sessionStorage.setItem(storage.value,JSON.stringify(tabs.value.filter(t=>router.resolve(t.id).query.record!=='new').map(t=>t.path.startsWith('/portals/')?t.path:t.id)))}catch{}},{deep:true})
async function select(id:string){
 const tab=tabs.value.find(t=>t.id===id)
 if(!tab)return
 await router.push(tab.url)
 await nextTick()
 if(active.value===id)strip.value?.focusActive()
}
async function close(id:string,mode:TabCloseMode){
 if(closing)return
 const snapshot=tabs.value
 const removed=closableTabs(snapshot,props.home,id,mode)
 if(!removed.length)return
 const actor=auth.user?.username
 const removedIds=new Set(removed.map(t=>t.id))
 closing=true
 try{
  if(removedIds.has(active.value)){
   const index=snapshot.findIndex(t=>t.id===id)
   const remaining=snapshot.filter(t=>!removedIds.has(t.id))
   const target=remaining.find(t=>t.id===id)
     ||snapshot.slice(0,index).reverse().find(t=>!removedIds.has(t.id))
     ||remaining[0]
   // Complete the normal route-leave guard before removing any page in the batch.
   const failure=await router.push(target?.url||props.home)
   if(failure||removedIds.has(active.value)||auth.user?.username!==actor)return
  }
  tabs.value=tabs.value.filter(t=>!removedIds.has(t.id))
  const remainingPaths=new Set(tabs.value.map(t=>t.path))
  for(const path of new Set(removed.map(t=>t.path))){
   if(!remainingPaths.has(path))forgetListState(actor||'',path)
  }
  await nextTick()
  strip.value?.focusActive()
 }finally{closing=false}
}
</script>
<template>
 <WorkspaceTabStrip v-if="!hideStrip&&tabs.length&&route.path!=='/no-access'" ref="strip" :tabs="tabs" :active="active" :home="home" @select="select" @close="close"/>
</template>
