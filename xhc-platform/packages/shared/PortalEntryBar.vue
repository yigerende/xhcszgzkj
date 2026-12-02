<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {api} from './api'
import {useAuth} from './auth'
import Icon from './Icon.vue'
import PageBar from './PageBar.vue'
const props=defineProps<{currentId:string;disabled?:boolean}>(),emit=defineEmits<{choose:[string]}>(),auth=useAuth()
const items=ref<any[]>([]),page=ref(1),pageSize=ref(10),total=ref(0),busy=ref(false),error=ref('')
let controller:AbortController|undefined,sequence=0
async function load(){const n=++sequence;controller?.abort();controller=new AbortController();busy.value=true;error.value='';try{const r=await api('/portal/options?'+new URLSearchParams({featured:'true',page:String(page.value),pageSize:String(pageSize.value)}),{signal:controller.signal});if(n===sequence){items.value=r.items;total.value=r.total}}catch(e){if(n===sequence&&!controller.signal.aborted){items.value=[];total.value=0;error.value='常用门户暂时无法读取'}}finally{if(n===sequence)busy.value=false}}
watch(()=>auth.user?.username,()=>{items.value=[];total.value=0;page.value=1;void load()})
onMounted(load);onBeforeUnmount(()=>{sequence++;controller?.abort()})
</script>
<template><nav v-if="total>1||error" class="portal-entry-bar" aria-label="常用门户"><span class="peb-label"><Icon name="grid"/>常用门户</span><div class="peb-items"><button v-for="p in items" :key="p.id" :class="{active:currentId===p.id}" :aria-current="currentId===p.id?'page':undefined" :title="p.description||p.name" :disabled="disabled||busy" @click="emit('choose',p.is_default?'':p.id)"><Icon :name="p.icon||'monitor'"/><span>{{p.name}}</span></button></div><p v-if="error" role="status">{{error}} <button @click="load">重试</button></p><PageBar v-if="total>10" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></nav></template>
<style scoped>
.portal-entry-bar{display:flex;align-items:center;flex-wrap:wrap;gap:12px;padding:12px 16px;margin:0 0 20px;border:1px solid #e4eaf3;border-radius:12px;background:#fff;min-width:0}.peb-label{display:flex;align-items:center;gap:7px;font-size:11px;color:#8b98ac;white-space:nowrap;margin-right:3px}.peb-label svg{width:14px;height:14px}.peb-items{display:flex;align-items:center;flex-wrap:wrap;gap:7px;flex:1}.peb-items button{display:flex;align-items:center;gap:7px;padding:8px 11px;border:1px solid transparent;background:#f7f9fc;border-radius:7px;color:#677b98;font:inherit;font-size:11px;cursor:pointer;transition:background .15s,color .15s}.peb-items button:hover{background:#edf3ff;color:#3767bd}.peb-items button.active{border-color:#d9e5fa;background:#edf3ff;color:#3566bd;font-weight:600}.peb-items svg{width:15px;height:15px}.portal-entry-bar p{color:#a9715b;font-size:12px}.portal-entry-bar button:focus-visible{outline:2px solid #5b83ce;outline-offset:2px}.portal-entry-bar :deep(.page-bar){width:100%;margin:0}@media(max-width:650px){.portal-entry-bar{padding:12px;gap:9px;margin-bottom:16px}.peb-label{width:100%;font-size:10px}.peb-items{gap:6px}.peb-items button{font-size:10px;padding:8px}.peb-items svg{width:13px;height:13px}}@media(prefers-reduced-motion:reduce){.peb-items button{transition:none}}
</style>
