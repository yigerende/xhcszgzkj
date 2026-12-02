<script setup lang="ts">
import {openExport} from '../../../../packages/shared/export-center'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {useRoute,useRouter,onBeforeRouteLeave} from 'vue-router'
import {showConfirmDialog,showToast} from 'vant'
import {useAuth} from '../../../../packages/shared/auth'
import {download} from '../../../../packages/shared/api'
import {recordApi,type PublishedModel,type BusinessRecord} from '../../../../packages/shared/model-api'
import {useMobileListState,openMobileBusiness,returnFromBusiness} from '../../../../packages/shared/mobile-list-state'
import PageBar from '../../../../packages/shared/PageBar.vue'
import MobileListHeader from '../../../../packages/shared/MobileListHeader.vue'
import MobileListTools from '../../../../packages/shared/MobileListTools.vue'
import RecordActions from '../../../../packages/shared/RecordActions.vue'
import MobileRecordCard from '../../../../packages/shared/MobileRecordCard.vue'
import ModelRecordPage from '../../../../packages/shared/ModelRecordPage.vue'
import '../../../../packages/shared/workspace.css'
const auth=useAuth(),route=useRoute(),router=useRouter()
const fixedModel=computed(()=>String(route.params.modelId||route.query.model||'')),modelId=ref(''),catalog=ref<Awaited<ReturnType<typeof recordApi.catalog>>>([]),definition=ref<PublishedModel>(),rows=ref<BusinessRecord[]>([]),q=ref(''),filters=ref<Record<string,string>>({}),archived=ref(false),page=ref(1),pageSize=ref(10),total=ref(0),loading=ref(false),busy=ref(false),error=ref('')
function created(id:string){void router.replace({path:route.path,query:{...route.query,record:id},state:{xhcReturn:window.history.state?.xhcReturn||null}})}
const recordId=computed(()=>typeof route.query.record==='string'?route.query.record:''),columns=computed(()=>definition.value?.schema.view?.columns.flatMap(c=>definition.value?.schema.fields.find(f=>f.key===c.field)||[])||[])
const state=useMobileListState(true,()=>({modelId:modelId.value,q:q.value,filters:filters.value,archived:archived.value,page:page.value,pageSize:pageSize.value}),s=>{modelId.value=s.modelId;q.value=s.q;filters.value=s.filters;archived.value=s.archived;page.value=s.page;pageSize.value=s.pageSize})
let seq=0
async function confirm(message:string){try{await showConfirmDialog({title:'操作确认',message});return true}catch{return false}}
async function load(){if(!modelId.value)return;const n=++seq;loading.value=true;error.value='';rows.value=[];try{const [d,r]=await Promise.all([recordApi.definition(modelId.value),recordApi.list(modelId.value,q.value,page.value,archived.value,filters.value,pageSize.value)]);if(n!==seq)return;definition.value=d;rows.value=r.items;total.value=r.total;if(!rows.value.length&&page.value>1){page.value=Math.max(1,Math.ceil(total.value/pageSize.value));await load()}}catch(e){if(n===seq){definition.value=undefined;error.value=(e as Error).message}}finally{if(n===seq){loading.value=false;if(!recordId.value)void state.restore()}}}
async function choose(id:string){modelId.value=id;page.value=1;q.value='';filters.value={};archived.value=false;definition.value=undefined;await load()}
async function init(){try{if(fixedModel.value)modelId.value=fixedModel.value;else{catalog.value=await recordApi.catalog();if(!catalog.value.some(m=>m.id===modelId.value))modelId.value=catalog.value[0]?.id||''}await load()}catch(e){error.value=(e as Error).message}}
function open(id:string){state.save();void openMobileBusiness(router,route,{path:route.path,query:{...route.query,record:id,...(!fixedModel.value?{model:modelId.value}:{})}})}
function close(){void returnFromBusiness(router,route.path)}
function exportCsv(){openExport(definition.value?.name||'业务台账',{source:'MODEL',id:modelId.value,q:q.value,filters:JSON.stringify(filters.value),archived:archived.value,page:page.value,pageSize:pageSize.value})}
const canCreate=computed(()=>auth.can('records:write')&&auth.can('model:'+modelId.value+':create')&&!definition.value?.schema.constraints?.some(c=>c.type==='CREATION_ACTION'))
watch(recordId,(id,old)=>{if(!id&&old){state.prepareReturn();void load()}})
watch(fixedModel,(id,old)=>{if(id&&id!==old&&id!==modelId.value)void choose(id)})
onBeforeRouteLeave(()=>{if(!recordId.value)state.save()});onBeforeUnmount(()=>seq++);void init()
</script>
<template><main class="mw mobile"><ModelRecordPage v-if="recordId&&modelId" :key="modelId+recordId" :model-id="modelId" :record-id="recordId" mobile :confirm="confirm" @close="close" @created="created"/><template v-else>
 <MobileListHeader :title="definition?.name||'业务台账'" :subtitle="definition?.description" :can-create="!!definition&&canCreate" :busy="loading" :can-export="auth.can('records:export')" :export-busy="busy" @create="open('new')" @refresh="load" @export="exportCsv"/>
 <label v-if="!fixedModel" class="m-ledger-selector">业务应用<select :value="modelId" @change="choose(($event.target as HTMLSelectElement).value)"><option v-for="m in catalog" :key="m.id" :value="m.id">{{m.name}}</option></select></label>
 <p v-if="error" class="mw-error" role="alert">{{error}}</p><section class="mw-panel"><nav class="mw-tabs"><button :class="{active:!archived}" @click="archived=false;page=1;load()">当前记录</button><button :class="{active:archived}" @click="archived=true;page=1;load()">已归档</button></nav>
 <MobileListTools :schema="definition?.schema" v-model:q="q" v-model:filters="filters" :busy="loading" label="搜索业务记录" placeholder="搜索标题 / 编号" @search="page=1;load()"/>
 <div class="m-ledger-count"><span>共 {{total}} 条</span></div>
 <p v-if="loading" class="mw-empty" role="status">正在读取台账…</p><template v-else-if="definition"><MobileRecordCard v-for="r in rows" :key="r.id" :record="r" :fields="definition.schema.fields" :columns="columns" :config="definition.schema.view?.mobile" :title-field="definition.schema.titleField" :detail-links="definition.schema.view?.detailLinks" @open="open(r.id)"><template v-if="!r.archived" #actions><RecordActions :model-id="modelId" :record="r" placement="LIST" :confirm="confirm" @changed="load"/></template></MobileRecordCard><van-empty v-if="!rows.length" description="暂无符合条件的记录"/></template>
 <PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="loading" @change="load"/>
 </section></template></main></template>
<style scoped>.m-ledger-selector{display:block;font-size:12px;color:#60748f;margin:16px 0}.m-ledger-selector select{display:block;width:100%;padding:12px;border:1px solid #dfe6ef;border-radius:9px;background:white;font-size:16px;margin-top:8px;color:#314967}.m-ledger-count{display:flex;align-items:center;justify-content:space-between;font-size:12px;color:#74849a;margin:12px 0}.m-ledger-count button{color:#3865b3;border:0;background:none;min-height:40px}.mw-panel>.mw-search{margin-top:16px}</style>
