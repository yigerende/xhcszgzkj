<script setup lang="ts">
import {ref,watch,onBeforeUnmount} from 'vue'
import {api} from './api'
import Icon from './Icon.vue'
import {useAuth} from './auth'
const auth=useAuth()
const props=defineProps<{source:'CRM'|'MODEL';target:string;recordId:string;mobile?:boolean}>()
const entries=ref<{model:string;name:string;view:string;field:string;canCreate:boolean;icon:string;path:string}[]>([]),error=ref('')
let controller:AbortController|undefined,seq=0
watch(()=>[props.source,props.target,props.recordId,auth.can('records:read')],async()=>{controller?.abort();controller=new AbortController();const n=++seq;entries.value=[];error.value='';if(!auth.can('records:read'))return;try{const r=await api<{items:typeof entries.value}>('/model-references/entries?'+new URLSearchParams({source:props.source,target:props.target,id:props.recordId}),{signal:controller.signal});if(n===seq)entries.value=r.items}catch(e){if(n===seq&&(e as Error).name!=='AbortError')error.value=(e as Error).message}},{immediate:true})
function link(e:typeof entries.value[number],create=false){const q:Record<string,string>=create?{record:'new',entryField:e.field,entryId:props.recordId}:{filters:JSON.stringify({[e.field]:props.recordId})};return (props.mobile?'/m':'')+e.path+'?'+new URLSearchParams(q)}
onBeforeUnmount(()=>{seq++;controller?.abort()})
</script>
<template><section v-if="entries.length||error" class="configured-entries"><header><b>关联业务</b><span>查看进展与发起协作</span></header><p v-if="error" role="alert">{{error}}</p><div><article v-for="e in entries" :key="e.model"><Icon :name="e.icon"/><b>{{e.name}}</b><a :href="link(e)" :target="mobile?undefined:'_blank'" rel="noopener">查看进展</a><a v-if="e.canCreate" :href="link(e,true)" :target="mobile?undefined:'_blank'" rel="noopener">＋ 发起</a></article></div></section></template>
<style scoped>.configured-entries{padding:20px!important;border:1px solid #e2e9f4;border-radius:9px;background:#fbfcff;margin:18px 0}.configured-entries header{display:flex;align-items:center;gap:12px;margin-bottom:14px}.configured-entries header b{font-size:13px;color:#4d6487}.configured-entries header span{font-size:11px;color:#95a4ba}.configured-entries>div{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}.configured-entries article{display:flex;align-items:center;gap:10px;padding:14px;border:1px solid #e4ebf5;border-radius:7px;background:#fff}.configured-entries article>.icon{color:#6d8cc3;width:20px;height:20px}.configured-entries article b{font-size:12px;font-weight:500;color:#5b7191;margin-right:auto}.configured-entries a{font-size:11px;color:#4168ce;white-space:nowrap}.configured-entries p{font-size:12px;color:#b2626b}</style>
