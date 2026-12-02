import {openExport} from './export-center'
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {onBeforeRouteLeave,onBeforeRouteUpdate,useRoute} from 'vue-router'
import {recordApi,type BusinessRecord,type ModelSchema,type PublishedModel,type RecordData} from './model-api'
import {download} from './api'
import type {FormRuntimeHandle} from './form-events'
import {useAuth} from './auth'

/** Shared business interaction; desktop and mobile supply their own presentation and confirmation UI. */
export function useRecords(confirm:(message:string)=>Promise<boolean>,notify:(message:string)=>void){
 const route=useRoute(),fixedModel=computed(()=>typeof route.params.modelId==='string'?route.params.modelId:typeof route.query.model==='string'?route.query.model:''),auth=useAuth(),catalog=ref<Awaited<ReturnType<typeof recordApi.catalog>>>([]),modelId=ref(''),definition=ref<PublishedModel>(),rows=ref<BusinessRecord[]>([]),total=ref(0),page=ref(1),pageSize=ref(10),query=ref(''),archived=ref(false),loading=ref(false),busy=ref(false),error=ref(''),dialogError=ref(''),opened=ref(false),mode=ref<'new'|'view'|'edit'>('view'),record=ref<BusinessRecord>(),data=ref<RecordData>({}),original=ref(''),schema=ref<ModelSchema>(),history=ref<Awaited<ReturnType<typeof recordApi.history>>>([])
 const formRuntime=ref<FormRuntimeHandle>()
 const filters=ref<Record<string,string>>({})
 let sequence=0,detailSequence=0,requestId='' 
 const dirty=computed(()=>opened.value&&mode.value!=='view'&&JSON.stringify(data.value)!==original.value)
 const can=(action:string)=>(action!=='create'||!definition.value?.schema.constraints?.some(c=>c.type==='CREATION_ACTION'))&&auth.can('records:read')&&auth.can('model:'+modelId.value+':read')&&(action==='read'||auth.can('records:write')&&auth.can('model:'+modelId.value+':'+action))
 async function list(){if(!modelId.value)return;const seq=++sequence;loading.value=true;error.value='';try{const r=await recordApi.list(modelId.value,query.value,page.value,archived.value,filters.value,pageSize.value);if(seq===sequence){rows.value=r.items;total.value=r.total}}catch(e){if(seq===sequence){rows.value=[];total.value=0;error.value=(e as Error).message}}finally{if(seq===sequence)loading.value=false}}
 async function choose(id:string){detailSequence++;modelId.value=id;filters.value={};page.value=1;query.value='';archived.value=false;definition.value=undefined;rows.value=[];await list();try{const r=await recordApi.definition(id);if(modelId.value===id){definition.value=r;if(typeof route.query.record==='string')await view({id:route.query.record} as BusinessRecord)}}catch(e){error.value=(e as Error).message}}
 async function refresh(){error.value='';try{if(fixedModel.value){catalog.value=[];await choose(fixedModel.value);return}catalog.value=await recordApi.catalog();if(catalog.value.some(m=>m.id===modelId.value))await choose(modelId.value);else if(catalog.value[0])await choose(catalog.value[0].id);else{modelId.value='';rows.value=[];definition.value=undefined}}catch(e){error.value=(e as Error).message}}
 async function create(){const n=++detailSequence,id=modelId.value;error.value='';try{const result=await recordApi.definition(id);if(n!==detailSequence||modelId.value!==id)return;definition.value=result;schema.value=result.schema;record.value=undefined;mode.value='new';data.value={};original.value=JSON.stringify(data.value);requestId=crypto.randomUUID();history.value=[];dialogError.value='';opened.value=true}catch(e){if(n===detailSequence)error.value=(e as Error).message}}
 async function view(row:BusinessRecord,edit=false){const n=++detailSequence,id=modelId.value;error.value='';try{const [result,events]=await Promise.all([recordApi.detail(id,row.id),recordApi.history(id,row.id)]);if(n!==detailSequence||modelId.value!==id)return;record.value=result;schema.value=result.schema;data.value={...result.data};original.value=JSON.stringify(data.value);mode.value=edit?'edit':'view';history.value=events;dialogError.value='';opened.value=true}catch(e){if(n===detailSequence)error.value=(e as Error).message}}
 async function save(draft=false){if(busy.value)return;busy.value=true;dialogError.value='';try{await formRuntime.value?.flush();if(formRuntime.value)data.value=await formRuntime.value.dispatch('BEFORE_SAVE');const after=await formRuntime.value?.prepare('AFTER_SAVE');if(mode.value==='new'){await recordApi.create(modelId.value,definition.value!.version,requestId,data.value,draft)}else{await recordApi.update(modelId.value,record.value!,data.value,draft)}try{await after?.()}catch(e){notify('记录已保存；完成事件提示：'+(e as Error).message)}opened.value=false;notify(draft?'草稿已保存，可稍后继续填写':'业务记录已保存');await list()}catch(e){dialogError.value=(e as Error).message}finally{busy.value=false}}
 function exportCsv(){openExport(definition.value?.name||'业务台账',{source:'MODEL',id:modelId.value,q:query.value,filters:JSON.stringify(filters.value),archived:archived.value,page:page.value,pageSize:pageSize.value})}
 async function archive(row:BusinessRecord){if(!await confirm('归档后，记录移入“已归档”列表，历史数据及操作记录保留。确定归档？'))return;busy.value=true;error.value='';try{await recordApi.archive(modelId.value,row);notify('记录已归档');await list()}catch(e){error.value=(e as Error).message}finally{busy.value=false}}
 async function close(){if(busy.value)return false;if(dirty.value&&!await confirm('尚有未保存的输入，确定放弃并关闭？'))return false;detailSequence++;opened.value=false;return true}
 async function leave(){return !busy.value&&(!dirty.value||await confirm('尚有未保存的输入，确定离开此页面？'))}
 function unload(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=''}}
 watch(fixedModel,()=>{opened.value=false;definition.value=undefined;rows.value=[];modelId.value='';refresh()})
 watch(()=>route.query.record,id=>{if(typeof id==='string'&&modelId.value)void view({id} as BusinessRecord)})
 onBeforeRouteLeave(leave);onBeforeRouteUpdate(leave);onMounted(()=>{refresh();window.addEventListener('beforeunload',unload)});onBeforeUnmount(()=>{sequence++;detailSequence++;window.removeEventListener('beforeunload',unload)})
 return {formRuntime,filters,exportCsv,canExport:()=>auth.can('records:export'),fixedModel,catalog,modelId,definition,rows,total,page,pageSize,query,archived,loading,busy,error,dialogError,opened,mode,record,data,schema,history,can,list,choose,refresh,create,view,save,archive,close}
}
