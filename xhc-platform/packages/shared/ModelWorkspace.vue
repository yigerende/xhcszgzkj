<script setup lang="ts">
import {openExport} from './export-center'
import {ref,computed,watch,onBeforeUnmount} from 'vue'
import {useRoute,useRouter,onBeforeRouteLeave,onBeforeRouteUpdate} from 'vue-router'
import {useMobileListState,openMobileBusiness,returnFromBusiness} from './mobile-list-state'
import ModelViewPage from './ModelViewPage.vue'
import {embeddedModelPage} from './model-page-frame'
import RecordActions from './RecordActions.vue'
import MobileListHeader from './MobileListHeader.vue'
import MobileListTools from './MobileListTools.vue'
import {api} from './api'
import {useAuth} from './auth'
import {displayValue,type ModelSchema,type WorkspaceView,type BusinessRecord,type ModelField,type RecordData} from './model-api'
import PageBar from './PageBar.vue'
import RecordFilters from './RecordFilters.vue'
import PersonalListViews from './PersonalListViews.vue'
import WorkspaceBoard from './WorkspaceBoard.vue'
import WorkspaceRows from './WorkspaceRows.vue'
import ModelRecordPage from './ModelRecordPage.vue'
import ModelAlerts from './ModelAlerts.vue'
import WorkspaceMetrics from './WorkspaceMetrics.vue'
import './workspace.css'
import {systemThemeSuite} from './system-theme'
const props=defineProps<{mobile?:boolean;defaultView?:string;confirm:(text:string)=>Promise<boolean>}>(),route=useRoute(),router=useRouter(),auth=useAuth()
const model=computed(()=>String(route.params.modelId)),viewId=computed(()=>String(route.query.view||route.params.viewId||props.defaultView||'main')),definition=ref<{name:string;description:string;schema:ModelSchema;view:WorkspaceView;canCreate:boolean}>(),rows=ref<BusinessRecord[]>([]),columns=ref<ModelField[]>([]),metrics=ref<any[]>([]),page=ref(1),pageSize=ref(10),total=ref(0),q=ref(''),filters=ref<Record<string,any>>({}),busy=ref(false),error=ref(''),metricError=ref(''),tabCounts=ref<Record<string,number>>({})
function exportData(){openExport(view.value?.name||definition.value?.name||'业务台账',{source:'WORKSPACE',id:model.value,view:viewId.value,q:q.value,filters:JSON.stringify(filters.value),page:page.value,pageSize:pageSize.value})}
function created(id:string){void router.replace({path:route.path,query:{...route.query,record:id},state:{xhcReturn:window.history.state?.xhcReturn||null}})}
const entryData=ref<RecordData>({}),entryReady=ref(false),entryError=ref('')
const personalPresentation=ref<{columns:any[];density:string}>({columns:[],density:''})
const shownColumns=computed(()=>personalPresentation.value.columns.length?personalPresentation.value.columns.flatMap(c=>columns.value.filter(f=>f.key===c.field)):columns.value)
function applyPersonalView(value:any){q.value=value.q;filters.value=value.filters;pageSize.value=value.pageSize;page.value=1;void load()}
const w=computed(()=>definition.value?.schema.workspace),view=computed(()=>w.value?.views.find(v=>v.id===viewId.value)||(definition.value?.view.id===viewId.value?definition.value.view:undefined)),recordId=computed(()=>typeof route.query.record==='string'?route.query.record:''),recordModel=computed(()=>typeof route.query.model==='string'?route.query.model:model.value)
const operationsList=computed(()=>systemThemeSuite.value==='operations'&&view.value?.type==='LIST')
const listTitle=computed(()=>{
 const general=['全部记录','全部数据','主视图']
 return operationsList.value&&general.includes(view.value?.name||'')?definition.value?.name:view.value?.name
})
const subtitle=computed(()=>w.value?.subtitle||definition.value?.description||'')
const views=computed(()=>w.value?.views.flatMap((v,i)=>{
 if(v.enabled===false)return []
 if(w.value?.navigationMode==='MODEL'){
  const entry=auth.user?.menus.find(m=>m.pageKey==='model:'+model.value)
  return [{...v,path:{path:entry?.path||route.path,query:{view:v.id}}}]
 }
 const menu=auth.user?.menus.find(m=>m.pageKey==='model-view:'+model.value+':'+v.id)||(i===0?auth.user?.menus.find(m=>m.pageKey==='model:'+model.value):undefined)
 return menu?.path?[{...v,path:{path:menu.path}}]:[]
})||[])
const viewQuery=computed(()=>typeof route.query.view==='string'?{view:route.query.view}:{})

const scheduleFrom=ref(new Date().toISOString().slice(0,10)),scheduleTo=ref(new Date(Date.now()+86400000*30).toISOString().slice(0,10)),workload=ref<any[]>([])
const groups=computed(()=>{const f=definition.value?.schema.fields.find(f=>f.key===view.value?.groupField);return [...(f?.options||[]),'未设置']})
const bounds=computed(()=>({first:Date.parse(scheduleFrom.value),last:Math.max(Date.parse(scheduleTo.value),Date.parse(scheduleFrom.value)+86400000)}))
function bar(r:BusinessRecord){const start=Date.parse(String(r.data[w.value?.planStart||''])),end=Date.parse(String(r.data[w.value?.planEnd||'']));if(!Number.isFinite(start)||!Number.isFinite(end))return null;const range=bounds.value.last-bounds.value.first;return {left:((Math.max(start,bounds.value.first)-bounds.value.first)/range*100)+'%',width:Math.max(1,(Math.min(end,bounds.value.last)-Math.max(start,bounds.value.first))/range*100)+'%'}}
let sequence=0,summarySequence=0,controller:AbortController|undefined,summaryController:AbortController|undefined
const listState=useMobileListState(true,()=>({page:page.value,pageSize:pageSize.value,q:q.value,filters:filters.value}),s=>{page.value=s.page;pageSize.value=s.pageSize;q.value=s.q;filters.value=s.filters})
onBeforeRouteLeave(()=>{if(!recordId.value)listState.save()})
onBeforeRouteUpdate((to,from)=>{if(!recordId.value&&(to.path!==from.path||to.query.view!==from.query.view))listState.save()})
function base(){return '/models/'+encodeURIComponent(model.value)+'/workspaces/'+encodeURIComponent(viewId.value)}
async function load(reset=false,keepChrome=false){
 controller?.abort();controller=new AbortController();const signal=controller.signal,n=++sequence,key=base();busy.value=true;error.value=''
 if(reset){
  if(!keepChrome)definition.value=undefined
  rows.value=[];columns.value=[];total.value=0;tabCounts.value={};metricError.value=''
  metrics.value=keepChrome?metrics.value.map(m=>({...m,value:undefined,status:'LOADING',note:'正在更新…'})):[]
  if(typeof route.query.filters==='string'&&route.query.filters.length<4000){try{const f=JSON.parse(route.query.filters);if(f&&typeof f==='object'&&!Array.isArray(f))filters.value=f}catch{}}
 }
 try{
  const d=await api<any>(key,{signal});if(n!==sequence)return;definition.value=d
  if(route.query.deskScan==='1'&&!recordId.value){
   if(d.view.type==='PAGE'||!canCreate.value){error.value='当前账号没有这项业务的新增权限';return}
   if(d.schema.workspace?.createWorkflow){await router.replace({path:'/requests/new',query:{flow:d.schema.workspace.createWorkflow}});return}
   await router.replace({path:route.path,query:{...viewQuery.value,record:'new',deskScan:'1'}});return
  }
  if(d.view.type==='PAGE'){metrics.value=[];rows.value=[];columns.value=[];total.value=0;return}
  if(reset){metrics.value=(d.schema.workspace?.metrics||[]).map((m:any)=>({...m,status:'LOADING',value:undefined,note:'正在更新…'}));void loadMetrics()}
  if(d.view.type==='BOARD'){rows.value=[];columns.value=[];total.value=0;return}
  const result=await api<any>(key+(d.view.type==='SCHEDULE'?'/schedule?':'/records?')+new URLSearchParams({q:q.value,page:String(page.value),pageSize:String(pageSize.value),filters:JSON.stringify(filters.value),...(d.view.type==='SCHEDULE'?{from:scheduleFrom.value,to:scheduleTo.value}:{})}),{signal})
  if(n!==sequence)return;rows.value=result.items;columns.value=result.columns;total.value=result.total;workload.value=result.workload||[]
 }catch(e){if(n===sequence&&(e as Error).name!=='AbortError'){rows.value=[];columns.value=[];total.value=0;metrics.value=[];tabCounts.value={};definition.value=undefined;summaryController?.abort();summarySequence++;error.value=(e as Error).message}}
 finally{if(n===sequence){busy.value=false;if(!recordId.value)void listState.restore()}}
}
async function loadMetrics(){if(view.value?.type==='PAGE')return;summaryController?.abort();summaryController=new AbortController();const n=++summarySequence,signal=summaryController.signal,key=base();metricError.value='';const current=()=>n===summarySequence&&!signal.aborted
 const metricsRequest=api<any>(key+'/metrics',{signal}).then(m=>{if(current())metrics.value=m.items},e=>{
  if(current()){metrics.value=[];metricError.value=(e as Error).message}
 })
 if(w.value?.appearance?.showViewTabs!==false&&w.value?.appearance?.showCounts!==false&&(views.value.length>1)){
  void api<any>(key+'/tabs',{signal}).then(t=>{if(current())tabCounts.value=Object.fromEntries(t.items.map((i:any)=>[i.id,i.total]))},()=>{if(current())tabCounts.value={}})
 }
 await metricsRequest
}

function open(r:BusinessRecord){listState.save();const target={path:route.path,query:{...viewQuery.value,record:r.id}};void (props.mobile?openMobileBusiness(router,route,target):router.push(target))}
const canCreate=computed(()=>view.value?.type==='PAGE'?false:w.value?.createWorkflow?auth.can('workflow:start')&&auth.can('flow:'+w.value.createWorkflow+':start')&&auth.canPath('/requests/new'):definition.value?.canCreate)
function create(){if(w.value?.createWorkflow){const target={path:'/requests/new',query:{flow:w.value.createWorkflow}};if(props.mobile)void router.push(target);else window.open(router.resolve(target).href,'_blank','noopener');return}listState.save();const target={path:route.path,query:{...viewQuery.value,record:'new'}};void (props.mobile?openMobileBusiness(router,route,target):router.push(target))}
function close(){if(props.mobile)void returnFromBusiness(router,router.resolve({path:route.path,query:viewQuery.value}).fullPath);else void router.push({path:route.path,query:viewQuery.value})}
watch(recordId,(id,old)=>{if(!id&&old){listState.prepareReturn();void load();void loadMetrics()}})
let entrySeq=0
watch(()=>[model.value,viewId.value,route.query.entryField,route.query.entryId,recordId.value],async()=>{const n=++entrySeq;entryReady.value=false;entryError.value='';entryData.value={};if(recordId.value!=='new'||typeof route.query.entryField!=='string'||typeof route.query.entryId!=='string'){entryReady.value=true;return}try{const r=await api<{data:RecordData}>('/model-references/initial?'+new URLSearchParams({model:model.value,view:viewId.value,field:route.query.entryField,id:route.query.entryId}));if(n===entrySeq){entryData.value=r.data;entryReady.value=true}}catch(e){if(n===entrySeq)entryError.value=(e as Error).message}},{immediate:true})
watch(()=>[model.value,viewId.value,route.query.filters],(next,previous)=>{if(previous&&(next[0]!==previous[0]||next[1]!==previous[1])){page.value=1;q.value='';filters.value={};listState.activate()}summaryController?.abort();summarySequence++;void load(true,!!previous&&next[0]===previous[0])},{immediate:true});onBeforeUnmount(()=>{entrySeq++;sequence++;summarySequence++;controller?.abort();summaryController?.abort()})
</script>
<template><main class="mw" :class="{mobile}" :data-accent="w?.appearance?.accent||'blue'"><p v-if="recordId&&!entryReady" class="mw-empty" :role="entryError?'alert':'status'">{{entryError||'正在读取关联信息…'}}</p><ModelRecordPage v-else-if="recordId" :initial="entryData" :key="recordModel+':'+recordId" :model-id="recordModel" :record-id="recordId" :mobile="mobile" :confirm="confirm" @close="close" @created="created"/><template v-else><MobileListHeader v-if="mobile" :title="listTitle||'正在打开工作台…'" :subtitle="w?.subtitle||definition?.description" :can-create="canCreate" :create-label="w?.createLabel" :busy="busy" :can-export="view?.type==='LIST'&&auth.can('records:export')" @export="exportData" @create="create" @refresh="load();loadMetrics()"/><header v-else class="mw-heading mw-list-hero"><div><small v-if="w?.eyebrow">{{w.eyebrow}}</small><h1>{{listTitle||'正在打开工作台…'}}</h1><p v-if="w?.subtitle||definition?.description">{{w?.subtitle||definition?.description}}</p></div><div class="mw-toolbar"><button v-if="view?.type==='LIST'&&auth.can('records:export')" @click="exportData">导出</button><button @click="load();loadMetrics()" :disabled="busy">刷新</button><button v-if="canCreate" class="primary" @click="create">＋ {{w?.createLabel||'新增记录'}}</button></div></header><p v-if="error" class="mw-error" role="alert">{{error}}</p><section v-if="operationsList&&!mobile" class="operations-filters" aria-label="台账筛选">
 <form class="mw-search" @submit.prevent="page=1;load()"><label>关键词<input v-model="q" maxlength="100" placeholder="名称 / 编号" aria-label="搜索记录"></label><button v-if="!definition?.schema.view?.filters?.length" type="submit" :disabled="busy">查询</button></form>
 <RecordFilters v-if="definition?.schema.view?.filters?.length" :schema="definition.schema" v-model="filters" :mobile="mobile" @search="page=1;load()"/>
</section><template v-if="view?.type!=='PAGE'"><WorkspaceMetrics :items="metrics" :appearance="w?.appearance" :mobile="mobile"/><p v-if="metricError" class="mw-error">汇总读取失败：{{metricError}}</p><p v-if="w?.sourceNotice&&(!operationsList||w.sourceNotice.trim()!==subtitle.trim())" class="mw-source">{{w.sourceNotice}}</p><ModelAlerts v-if="definition?.schema.alerts?.length" :key="model" :model="model" @open="id=>router.push({path:route.path,query:{...viewQuery,record:id}})"/></template><nav class="mw-tabs" v-if="!embeddedModelPage&&w?.appearance?.showViewTabs!==false&&views.length>1"><router-link v-for="v in views" :key="v.id" :to="v.path" :class="{active:v.id===viewId}">{{v.name}}<small v-if="!embeddedModelPage&&w?.appearance?.showCounts!==false&&tabCounts[v.id]!==undefined">{{tabCounts[v.id]}}</small></router-link></nav><section class="mw-panel" :class="{'mw-page-panel':view?.type==='PAGE'}"><ModelViewPage v-if="view?.type==='PAGE'&&!busy" :key="model+':'+viewId" :model="model" :view="viewId" :name="view.name" :mobile="mobile" :confirm="confirm"/><p v-else-if="view?.type==='PAGE'" class="mw-empty" role="status">正在加载页面…</p><template v-else><div class="mw-list-heading"><div><h2>{{view?.name||definition?.name||'业务记录'}}</h2><span>共 {{total}} 条 · 当前授权范围</span></div><form v-if="!mobile&&!operationsList" class="mw-search" @submit.prevent="page=1;load()"><input v-model="q" maxlength="100" placeholder="搜索名称 / 编号" aria-label="搜索记录"/><button type="submit" :disabled="busy">查询</button></form></div><PersonalListViews v-if="definition" :key="model+viewId" :storage-key="'list:'+model+':'+viewId" :state="{q,filters,pageSize}" :fields="definition.schema.fields" :columns="definition.schema.view?.columns||columns.map(f=>({field:f.key,width:160}))" :filter-keys="definition.schema.view?.filters" :mobile="mobile" @apply="applyPersonalView" @presentation="personalPresentation=$event"/><MobileListTools v-if="mobile" :schema="definition?.schema" v-model:q="q" v-model:filters="filters" :busy="busy" @search="page=1;load()"/><RecordFilters v-else-if="!operationsList&&definition?.schema.view?.filters?.length" :schema="definition.schema" v-model="filters" :mobile="mobile" @search="page=1;load()"/><WorkspaceBoard v-if="view?.type==='BOARD'" :key="model+':'+viewId" :base="base()" :q="q" :filters="filters" :owner-field="w?.ownerField" :mobile="mobile" @open="open"/><template v-else-if="view?.type==='SCHEDULE'"><div class="mw-schedule-window"><label>开始<input v-model="scheduleFrom" type="date"/></label><label>结束<input v-model="scheduleTo" type="date"/></label><button type="button" @click="page=1;load()">更新排期</button><small>当前时间窗共 {{total}} 项 · 区间交叠任务</small></div><div v-if="workload.length" class="mw-workload"><span v-for="p in workload" :key="p.id">{{p.name}} <b>{{p.total}} 项</b></span><small>按当前筛选与时间窗统计，最多显示 100 位负责人；数量不等同于工时。</small></div><div class="mw-schedule"><header><span>任务 / 负责人</span><div><b>{{new Date(bounds.first).toLocaleDateString()}}</b><b>{{new Date(bounds.last).toLocaleDateString()}}</b></div></header><div v-for="r in rows" :key="r.id" class="mw-schedule-row"><button @click="open(r)">{{r.title}}<small>{{displayValue(r.data[w?.ownerField||''])}}</small></button><div class="mw-track"><button v-if="bar(r)" :style="bar(r)!" @click="open(r)" :title="displayValue(r.data[w?.planStart||''])+' — '+displayValue(r.data[w?.planEnd||''])">{{displayValue(r.data[w?.statusField||''])}}</button><span v-else>待安排计划日期</span></div></div><p v-if="!rows.length" class="mw-empty">暂无已排期记录</p></div></template><WorkspaceRows v-else :list-columns="personalPresentation.columns.length?personalPresentation.columns:definition?.schema.view?.columns" :rows="rows" :columns="shownColumns" :mobile="mobile" :busy="busy" :appearance="{...w?.appearance,...(personalPresentation.density?{density:personalPresentation.density as any}:{})}" :mobile-config="definition?.schema.view?.mobile" :status-field="w?.statusField" :detail-links="definition?.schema.view?.detailLinks" :title-field="definition?.schema.titleField" :fields="definition?.schema.fields" @open="open"><template #actions="{row}"><RecordActions :model-id="model" :record="row" placement="LIST" :confirm="confirm" @changed="load();loadMetrics()"/></template></WorkspaceRows><footer class="mw-pagination"><span>{{view?.type==='ANALYSIS'?'金额按来源核对，工时按任务归集':'数据与字段使用实时授权'}} · 每页 {{pageSize}} 条</span><PageBar v-if="view?.type!=='BOARD'" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load()"/></footer></template></section></template></main></template>
<style scoped>.mw-schedule-window{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:12px 0;color:#6b83a4;font-size:12px}.mw-schedule-window label{display:flex;align-items:center;gap:6px}.mw-schedule-window input,.mw-schedule-window button{border:1px solid #dce5f2;border-radius:6px;padding:8px;background:var(--xhc-surface,#fff);color:inherit}.mw-workload{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px;font-size:12px}.mw-workload>span{background:var(--xhc-surface-subtle,#f0f5fb);padding:7px 10px;border-radius:6px;color:#6b84a6}.mw-workload b{font-weight:500;color:#496ea9}.mw-workload small{width:100%;font-size:11px;color:#96a4b7}.mw-schedule{overflow-x:auto;max-width:100%}@media(max-width:600px){.mw-schedule-window input,.mw-schedule-window button{min-height:44px;box-sizing:border-box}.mw-schedule{font-size:12px}}</style>
