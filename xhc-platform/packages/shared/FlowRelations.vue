<script setup lang="ts">
import {ref,watch} from 'vue'
import {api} from './api'
import {approvalText} from './flow-api'
import PageBar from './PageBar.vue'
const props=defineProps<{id:string;mobile?:boolean}>(),open=ref(false),rows=ref<any[]>([]),page=ref(1),pageSize=ref(10),total=ref(0),busy=ref(false),error=ref('')
let request=0
async function load(){if(!open.value)return;const token=++request;busy.value=true;error.value='';try{const result=await api<any>('/flows/runs/'+props.id+'/related?'+new URLSearchParams({page:String(page.value),pageSize:String(pageSize.value)}));if(token===request){rows.value=result.items;total.value=result.total}}catch(e){if(token===request){rows.value=[];total.value=0;error.value=(e as Error).message}}finally{if(token===request)busy.value=false}}
watch(()=>props.id,()=>{request++;open.value=false;rows.value=[];page.value=1;total.value=0})
</script>
<template><details class="flow-relations" @toggle="open=($event.target as HTMLDetailsElement).open;load()"><summary>关联主子流程</summary><p v-if="error" role="alert">{{error}}</p><p v-else-if="!busy&&!rows.length">暂无已开放且有权查看的关联流程。</p><div v-for="row in rows" :key="row.id" class="relation-row"><span>{{row.relation}}</span><a :href="(mobile?'/m':'')+'/requests?run='+row.id" target="_blank" rel="noopener">{{row.name}} ↗</a><small>{{approvalText(row.status)}}</small></div><PageBar v-if="total" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></details></template>
<style scoped>.flow-relations{margin:22px 0 0;padding:16px 0;border-top:1px solid var(--el-border-color-light,#e1e8f1);font-size:12px}summary{cursor:pointer;color:var(--el-color-primary,#597dbb)}p{font-size:11px;color:var(--el-text-color-secondary,#8497af);line-height:1.8}.relation-row{display:flex;gap:12px;align-items:center;margin-top:15px}.relation-row span,small{font-size:10px;color:var(--el-text-color-secondary,#8497af)}.relation-row a{flex:1;color:var(--el-color-primary,#597dbb);text-decoration:none}</style>
