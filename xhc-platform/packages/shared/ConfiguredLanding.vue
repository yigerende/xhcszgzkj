<script setup lang="ts">
import {computed,ref,shallowRef,watch,type Component} from 'vue'
import {useRoute} from 'vue-router'
import {useAuth} from './auth'
import {readMenuEntry,takePortalTransition} from './portal-navigation'
import PortalDashboard from './PortalDashboard.vue'

defineProps<{fallback:Component;mobile?:boolean}>()
const route=useRoute(),auth=useAuth()
const menuId=computed(()=>auth.user?.menus.find(m=>m.path===route.path)?.id)
const layout=shallowRef<{id:string;configuration:any}>(),loading=ref(true),error=ref(''),retry=ref(0)
watch([menuId,()=>auth.user?.username,()=>auth.can('portals:read'),retry],async([menu,actor,canRead],_,invalidate)=>{
 const request=new AbortController()
 invalidate(()=>request.abort())
 layout.value=undefined;error.value='';loading.value=!!(menu&&actor&&canRead)
 if(!loading.value)return
 try{
  const prepared=takePortalTransition(route.meta,auth.user?.username,'menu:'+menu)
  if(prepared?.error)throw prepared.error
  const entry=prepared?.layout??await readMenuEntry(String(menu),request.signal)
  if(!request.signal.aborted&&entry.id)layout.value=entry
 }catch(e){if(!request.signal.aborted)error.value=(e as Error).message}
 finally{if(!request.signal.aborted)loading.value=false}
},{immediate:true})
</script>
<template>
 <p v-if="loading" role="status">正在打开工作台…</p>
 <p v-else-if="error" role="alert">{{error}} <button @click="retry++">重试</button></p>
 <PortalDashboard v-else-if="layout" :key="layout.id" :portal-id="layout.id" :initial-layout="layout" :mobile="mobile"/>
 <component v-else :is="fallback"/>
</template>
