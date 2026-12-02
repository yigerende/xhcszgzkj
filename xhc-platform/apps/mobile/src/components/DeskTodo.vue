<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {api} from '../../../../packages/shared/api'
import {useAuth,type MobileApplication} from '../../../../packages/shared/auth'
import PortalExtraWidget from '../../../../packages/shared/PortalExtraWidget.vue'
import DeskPersonalList from './DeskPersonalList.vue'
const props=defineProps<{app:MobileApplication}>(),auth=useAuth()
const widgets=ref<any[]>([]),busy=ref(false),error=ref(''),retry=ref(0)
const canApprove=computed(()=>auth.canPath('/requests/tasks')&&auth.can('workflow:approve'))
watch([()=>props.app,retry],async(_,__,cleanup)=>{
 const controller=new AbortController();cleanup(()=>controller.abort());widgets.value=[];error.value='';busy.value=false
 if(!props.app.portalId||!props.app.todoWidgets?.length)return
 busy.value=true
 try{const r=await api('/portal/layout?portalId='+props.app.portalId,{signal:controller.signal})
  const all=r.configuration.widgets||[]
  widgets.value=props.app.todoWidgets.flatMap(id=>all.filter((w:any)=>w.id===id&&w.mobileVisible!==false&&['crmRecords','records'].includes(w.type)))
 }catch(e){if(!controller.signal.aborted)error.value=(e as Error).message}
 finally{if(!controller.signal.aborted)busy.value=false}
},{immediate:true})
</script>
<template><section class="desk-todo"><h1>{{app.todoLabel||'岗位待办'}}</h1><van-loading v-if="busy" vertical/><p v-if="error" role="alert">{{error}} <button @click="retry++">重试</button></p><PortalExtraWidget v-for="w in widgets" :key="w.id" :widget="w" :portal-id="app.portalId" mobile/><DeskPersonalList v-if="canApprove" :app="app" tasks/><van-empty v-if="!busy&&!error&&!widgets.length&&!canApprove" description="暂无可办理的事项"/></section></template>
<style scoped>.desk-todo{display:grid;gap:14px}.desk-todo h1{font-size:22px;margin:8px 0 0}.desk-todo :deep(.cw){margin:0;min-width:0}</style>
