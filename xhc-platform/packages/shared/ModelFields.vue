<script setup lang="ts">
import {computed,toRaw,ref,onMounted,onBeforeUnmount,watch,nextTick,provide,inject} from 'vue'
import {executeFormEvent,prepareFormEvent,applyScriptCommands,matchesEvent,type FormEventName,type FormEventDetail,type IssuedScript,type RowMutation} from './form-events'
import {api} from './api'
import {requiredIssues,type FormIssue} from './form-validation'
import {devicePresentation} from './form-device-layout'
import {watchedLinkFields} from './form-data-links'
import {evaluatePresentation,presentationFields,formSidePadding} from './form-presentation'
import type {ModelField,ModelSchema,RecordData} from './model-api'
import {calculate} from './model-calculations'
import ModelFieldValue from './ModelFieldValue.vue'
import FormDivider from './FormDivider.vue'
import {formLayoutFields} from './form-dividers'
import './form-style-templates.css'
const props=defineProps<{rowColumns?:ModelField[];continuous?:boolean;modelId?:string;modelVersion?:number;workflowId?:string;workflowVersion?:number;workflowRevision?:number;taskId?:string;decisionId?:number;schema:ModelSchema;modelValue:RecordData;disabled?:boolean;readOnly?:boolean;mobile?:boolean;recordId?:string;runId?:string}>()
const inheritedContinuous=inject<import('vue').ComputedRef<boolean>|undefined>('xhc-workflow-continuous',undefined)
const continuous=computed(()=>!!(props.rowColumns||props.continuous||props.workflowId||props.runId||props.decisionId||inheritedContinuous?.value))
provide('xhc-workflow-continuous',continuous)
const emit=defineEmits<{ 'update:modelValue':[value:RecordData] }>()
const displaySchema=computed(()=>({...props.schema,presentation:devicePresentation(props.schema.presentation||{},!!props.mobile)}))
const evaluated=computed(()=>evaluatePresentation(props.schema,toRaw(props.modelValue)))
const rendered=computed(()=>props.disabled?props.modelValue:calculate(props.schema,evaluated.value.data))
const scriptStates=ref<Record<string,{hidden?:boolean;readOnly?:boolean;required?:boolean}>>({}),scriptMessages=ref<string[]>([]),scriptError=ref('')
const viewFields=computed(()=>presentationFields(displaySchema.value,toRaw(props.modelValue)).map(f=>{const state=scriptStates.value[f.key]||{};return {...f,hidden:f.hidden||state.hidden,readOnly:f.readOnly||state.readOnly,required:!!(f.required||state.required)}}))
const formRoot=ref<HTMLElement>(),issues=ref<FormIssue[]>([]),linking=ref(0),linkResult=ref('')
async function locateIssue(issue:FormIssue){const key=issue.path.split(/[.\[]/)[0]!,f=viewFields.value.find(f=>f.key===key);if(f){activeGroup.value=f.group||'基本信息';collapsed.value=collapsed.value.filter(g=>g!==activeGroup.value)}await nextTick();let target=formRoot.value?.querySelector<HTMLElement>('[data-form-field="'+CSS.escape(key)+'"]');const row=issue.path.match(/\[(\d+)\]\.(.+)$/);if(row)target=target?.querySelector<HTMLElement>('[data-detail-row="'+row[1]+'"] [data-form-field="'+CSS.escape(row[2]!)+'"]')||target;target?.scrollIntoView({block:'center',inline:'nearest',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});target?.querySelector<HTMLElement>('input:not(:disabled),select:not(:disabled),textarea:not(:disabled),button:not(:disabled)')?.focus({preventScroll:true})}
function collectInvalid(){if(props.rowColumns)return;const found:FormIssue[]=[];for(const el of formRoot.value?.querySelectorAll<HTMLInputElement>('input,select,textarea')||[]){if(!el.willValidate||el.validity.valid)continue;const container=el.closest<HTMLElement>('[data-form-field]'),row=el.closest<HTMLElement>('[data-detail-row]'),parent=row?.closest<HTMLElement>('[data-form-field]');const path=(parent?parent.dataset.formField+'['+row!.dataset.detailRow+'].':'')+(container?.dataset.formField||'');if(!found.some(i=>i.path===path))found.push({path,label:(parent?parent.dataset.fieldLabel+' · 第 '+(Number(row!.dataset.detailRow)+1)+' 行 · ':'')+(container?.dataset.fieldLabel||'字段'),message:el.validationMessage})}issues.value=found}
function validateRequired(){issues.value=requiredIssues(viewFields.value,props.modelValue,'','',displaySchema.value.presentation?.removedFields||[],evaluated.value.modes);if(issues.value.length){void locateIssue(issues.value[0]!);throw new Error('还有 '+issues.value.length+' 处需要完善，请查看表单顶部提示')}}
const fieldRefs=ref<{flush:()=>Promise<void>;flushInputs:()=>Promise<void>}[]>([])
const activeGroup=ref(''),collapsed=ref<string[]>([])
const groups=computed(()=>[...new Set(viewFields.value.filter(f=>!f.hidden&&!displaySchema.value.presentation?.removedFields?.includes(f.key)).map(f=>f.group||'基本信息'))])
const effectiveGroup=computed(()=>groups.value.includes(activeGroup.value)?activeGroup.value:groups.value[0])
const grouped=computed(()=>!displaySchema.value.presentation?.dividers?.length&&!continuous.value&&viewFields.value.filter(f=>!f.hidden&&!displaySchema.value.presentation?.removedFields?.includes(f.key)).some(f=>f.group))
const displayFields=computed(()=>{const fields=viewFields.value.filter(f=>!f.hidden&&!displaySchema.value.presentation?.removedFields?.includes(f.key));return grouped.value?groups.value.flatMap(group=>fields.filter(f=>(f.group||'基本信息')===group)):fields})
const layoutFields=computed(()=>props.rowColumns?formLayoutFields(displayFields.value):formLayoutFields(displayFields.value,displaySchema.value.presentation?.dividers,columns.value))
function firstGroup(index:number){return index===0||(displayFields.value[index-1]?.group||'基本信息')!==(displayFields.value[index]?.group||'基本信息')}
function showField(group:string){return !grouped.value||(displaySchema.value.presentation?.groupDisplay==='tabs'?effectiveGroup.value===group:displaySchema.value.presentation?.groupDisplay==='accordion'?!collapsed.value.includes(group):true)}
function toggleGroup(group:string){collapsed.value=collapsed.value.includes(group)?collapsed.value.filter(g=>g!==group):[...collapsed.value,group]}
const columns=computed(()=>props.rowColumns?.length||displaySchema.value.presentation?.columns||props.schema.columns||2)
type QueuedEvent={event:FormEventName;field:string;detail:FormEventDetail}
const linkedFileRecords=ref<Record<string,string>>({})
async function resolveLinks(field:string){
 if(!props.modelId||!props.modelVersion||props.readOnly||!(props.schema.presentation?.dataLinks||[]).some(l=>watchedLinkFields(l).includes(field)))return
 const version=revision;linking.value++;linkResult.value=''
 try{const result=await api<{patch:RecordData;fileRecords:Record<string,string>}>('/form-links/resolve',{method:'POST',body:JSON.stringify({modelId:props.modelId,modelVersion:props.modelVersion,recordId:props.recordId,runId:props.runId,taskId:props.taskId,workflowId:props.workflowId,workflowVersion:props.workflowVersion,workflowRevision:props.workflowRevision,changed:[field],data:props.modelValue})});if(disposed)return;if(version!==revision){enqueue('CHANGE',field);return}
 for(const key of Object.keys(result.patch)){const f=viewFields.value.find(f=>f.key===key);if(!f||f.readOnly||f.hidden)throw new Error('联动目标没有编辑权限')}
 linkResult.value=Object.keys(result.patch).length?'关联字段已更新':'未带出新值，请检查已填写的条件';linkedFileRecords.value={...linkedFileRecords.value,...result.fileRecords};emit('update:modelValue',calculate(props.schema,{...props.modelValue,...result.patch}));await nextTick()
 }catch(e){if(disposed)return;if(version!==revision){enqueue('CHANGE',field);return}scriptError.value=(e as Error).message;throw e}finally{linking.value--}
}
const queue=new Map<string,QueuedEvent>(),fills=new Set<Promise<void>>(),fillVersions=new Map<string,number>()
let revision=0,processing:Promise<void>|undefined,changeTimer:ReturnType<typeof setTimeout>|undefined,disposed=false
function enqueue(event:FormEventName,field='',detail:FormEventDetail={}){queue.set(event+':'+field+':'+(detail.rowIndex??''),{event,field,detail})}
async function dispatch(event:FormEventName,field='',issued?:IssuedScript[],detail:FormEventDetail={}):Promise<RecordData>{
 if(!props.modelId||!props.modelVersion||!(props.schema.presentation?.events||[]).some(b=>matchesEvent(b,event,field))){if(event==='BEFORE_SUBMIT')validateRequired();return props.modelValue}
 const version=revision;scriptError.value='';const snapshot=JSON.parse(JSON.stringify(props.modelValue)) as RecordData
 if(detail.table&&detail.rowIndex!==undefined&&event!=='ROW_REMOVE'){const rows=snapshot[detail.table];if(Array.isArray(rows))detail={...detail,row:rows[detail.rowIndex] as RecordData}}
 try{const commands=await executeFormEvent({modelId:props.modelId,modelVersion:props.modelVersion,recordId:props.recordId,runId:props.runId,taskId:props.taskId,workflowId:props.workflowId,workflowVersion:props.workflowVersion,workflowRevision:props.workflowRevision},props.schema,snapshot,event,field,issued,detail)
  if(disposed)return props.modelValue
  if(version!==revision&&['LOAD','CHANGE','ROW_ADD','ROW_REMOVE'].includes(event)){enqueue(event,field,detail);return props.modelValue}
  if(props.readOnly&&['LOAD','CHANGE','ROW_ADD','ROW_REMOVE'].includes(event)&&commands.some(c=>c.type==='set'||c.type==='rowSet'))throw new Error('只读表单不能执行字段赋值')
  const result=applyScriptCommands({...props.schema,fields:presentationFields(props.schema,snapshot)},snapshot,commands,event)
  for(const [key,state] of Object.entries(result.states))scriptStates.value[key]={...scriptStates.value[key],...state}
  scriptMessages.value=result.messages
  if(result.errors.length)throw new Error(result.errors.join('；'))
  if(!event.startsWith('AFTER_')&&!['BEFORE_RETURN','BEFORE_REJECT','BEFORE_RESUBMIT'].includes(event)){emit('update:modelValue',calculate(props.schema,result.data));await nextTick()}
  if(event==='BEFORE_SUBMIT')validateRequired();return result.data
 }catch(e){if(disposed)return props.modelValue;if(version!==revision&&['LOAD','CHANGE','ROW_ADD','ROW_REMOVE'].includes(event)){enqueue(event,field,detail);return props.modelValue}scriptError.value=(e as Error).message;throw e}
}
function drain():Promise<void>{
 if(processing)return processing
 processing=(async()=>{await nextTick();while(queue.size&&!disposed){const [key,item]=queue.entries().next().value!;queue.delete(key);if(item.event==='CHANGE')await resolveLinks(item.field);await dispatch(item.event,item.field,undefined,item.detail)}})().finally(()=>{processing=undefined})
 return processing
}
function schedule(){if(changeTimer)clearTimeout(changeTimer);changeTimer=setTimeout(()=>{changeTimer=undefined;void drain().catch(()=>{})},200)}
async function settle(){for(const field of fieldRefs.value)await field.flushInputs();while(fills.size)await Promise.all([...fills]);if(changeTimer){clearTimeout(changeTimer);changeTimer=undefined}await drain();if(scriptError.value)throw new Error(scriptError.value)}
// Finish scripts using old row indexes before changing structure. Removing an invalid row remains possible.
async function beforeRowChange(){await settle().catch(()=>{});while(queue.size&&!disposed)await drain().catch(()=>{})}
async function flush(){for(const field of fieldRefs.value)await field.flush();await settle()}
function applyUpdate(key:string,value:RecordData[string],mutation?:RowMutation){
 revision++;issues.value=issues.value.filter(i=>i.path!==key&&!i.path.startsWith(key+'['));const previous=props.modelValue[key];emit('update:modelValue',calculate(props.schema,evaluatePresentation(props.schema,{...toRaw(props.modelValue),[key]:value}).data));scriptError.value=''
 const f=props.schema.fields.find(f=>f.key===key)
 if(f?.type==='subtable'&&Array.isArray(value)){
  const old=Array.isArray(previous)?previous as RecordData[]:[],rows=value as RecordData[]
  if(rows.length!==old.length){const added=rows.length>old.length;let index=mutation?.index??0;if(!mutation)while(index<Math.min(rows.length,old.length)&&JSON.stringify(rows[index])===JSON.stringify(old[index]))index++;enqueue(added?'ROW_ADD':'ROW_REMOVE',key,{table:key,rowIndex:index,row:(added?rows[index]:old[index])||{}})}
  else rows.forEach((row,index)=>{for(const child of f.config?.fields||[])if(JSON.stringify(row[child.key])!==JSON.stringify(old[index]?.[child.key]))enqueue('CHANGE',key+'.'+child.key,{table:key,rowIndex:index,row})})
 }else enqueue('CHANGE',key)
 schedule()
}
function update(key:string,value:RecordData[string],mutation?:RowMutation){
 const f=props.schema.fields.find(f=>f.key===key),mappings=f?.config?.fillMappings||[]
 if(f?.type!=='browser'||!mappings.length){applyUpdate(key,value,mutation);return}
 const seq=(fillVersions.get(key)||0)+1;fillVersions.set(key,seq)
 const fill=(async()=>{let source:Record<string,unknown>={}
  if(Array.isArray(value)&&value.length){const chosen=value[0] as {id:string},c=f.config!;const result=await api<{items:{values:Record<string,unknown>}[]}>('/browsers/'+c.browserId+'/records?'+new URLSearchParams({version:String(c.version),record:chosen.id}));if(!result.items[0])throw new Error('来源记录不可用');source=result.items[0].values}
  if(seq!==fillVersions.get(key)||disposed)return
  const next={...props.modelValue};for(const m of mappings){const target=viewFields.value.find(f=>f.key===m.target);if(!target||target.readOnly||target.hidden)throw new Error('没有带出目标字段的编辑权限');next[m.target]=(source[m.source]??null) as RecordData[string];enqueue('CHANGE',m.target)}
  emit('update:modelValue',next);await nextTick();applyUpdate(key,value)
 })();fills.add(fill);void fill.catch(e=>{if(seq===fillVersions.get(key))scriptError.value=(e as Error).message}).finally(()=>fills.delete(fill))
}
onMounted(()=>{enqueue('LOAD');void drain().catch(()=>{})})
watch(()=>props.recordId,(id,old)=>{if(!old||id===old)return;revision++;queue.clear();scriptStates.value={};scriptMessages.value=[];scriptError.value='';enqueue('LOAD');void drain().catch(()=>{})})
onBeforeUnmount(()=>{disposed=true;revision++;if(changeTimer)clearTimeout(changeTimer)})
async function buttonEvent(field:string){try{await flush();await dispatch('BUTTON',field)}catch{}}
async function prepare(event:FormEventName){if(!props.modelId||!props.modelVersion)return async()=>props.modelValue;const issued=await prepareFormEvent({modelId:props.modelId,modelVersion:props.modelVersion,recordId:props.recordId,runId:props.runId,taskId:props.taskId,workflowId:props.workflowId,workflowVersion:props.workflowVersion,workflowRevision:props.workflowRevision},props.schema,event);return ()=>dispatch(event,'',issued)}
defineExpose({dispatch,flush,prepare})
</script>
<template><div ref="formRoot" @invalid.capture="collectInvalid" class="model-input-scroll" :data-form-style="displaySchema.presentation?.styleTemplate" :style="{paddingInline:rowColumns?'0':formSidePadding(displaySchema.presentation,mobile)}" :class="[displaySchema.presentation?.density,'labels-'+displaySchema.presentation?.labelPosition,{'xhc-form-style':!!displaySchema.presentation?.styleTemplate,'mobile-form':mobile,'detail-row-form':!!rowColumns}]"><div v-if="issues.length" class="form-issue-summary" role="alert"><strong>{{issues.length}} 处需要完善</strong><button v-for="issue in issues" :key="issue.path" type="button" @click="locateIssue(issue)">{{issue.label}}：{{issue.message}}</button></div><p v-if="linking||linkResult" class="form-link-status" role="status">{{linking?'正在带出关联字段…':linkResult}}</p><p v-if="scriptError" class="form-rule-error" role="alert">{{scriptError}}</p><p v-for="message in scriptMessages" :key="message" class="form-runtime-message" role="status">{{message}}</p><div v-if="!disabled" class="form-runtime-buttons"><button v-for="(binding,i) in displaySchema.presentation?.events?.filter(b=>b.event==='BUTTON')||[]" :key="i" type="button" @click="buttonEvent(binding.field||'')">{{schema.fields.find(f=>f.key===binding.field)?.label||'表单操作'}} · 执行</button></div><header v-if="displaySchema.presentation?.title||displaySchema.presentation?.description" class="form-view-heading"><h3>{{displaySchema.presentation.title}}</h3><p>{{displaySchema.presentation.description}}</p></header><p v-for="message in evaluated.errors" :key="message" class="form-rule-error" role="alert">{{message}}</p><nav v-if="grouped &amp;&amp; displaySchema.presentation?.groupDisplay==='tabs'" class="form-group-tabs" aria-label="表单分组"><button v-for="group in groups" :key="group" type="button" :class="{active:effectiveGroup===group}" @click="activeGroup=group">{{group}}</button></nav><div class="model-input-grid" :class="{'model-mobile-fields':mobile}" :style="{'--form-columns':columns,gridTemplateColumns:rowColumns?'var(--detail-tracks)':undefined,'--form-min-width':!mobile&&!rowColumns&&columns>4?(columns*148-24)+'px':'0px'}"><template v-for="(f,index) in layoutFields" :key="f.key"><div v-if="grouped &amp;&amp; firstGroup(index) &amp;&amp; displaySchema.presentation?.groupDisplay!=='tabs'" class="form-group-heading"><button v-if="displaySchema.presentation?.groupDisplay==='accordion'" type="button" :aria-expanded="!collapsed.includes(f.group||'基本信息')" @click="toggleGroup(f.group||'基本信息')">{{collapsed.includes(f.group||'基本信息')?'＋':'－'}} {{f.group||'基本信息'}}</button><b v-else>{{f.group||'基本信息'}}</b></div><FormDivider v-if="f.divider" :divider="f.divider"/><div v-else v-show="showField(f.group||'基本信息')" class="model-field" :data-form-field="f.key" :data-field-label="f.label" :class="[f.tone,{'has-error':issues.some(i=>i.path===f.key)}]" :style="{'--field-span':rowColumns?1:f.width,gridColumn:rowColumns?String(rowColumns.findIndex(c=>c.key===f.key)+1):undefined,gridRow:rowColumns?1:undefined}"><h3 v-if="f.type==='section'" class="model-section">{{f.label}}</h3><template v-else><label v-if="!rowColumns">{{f.label}} <em v-if="f.required">*</em><small v-if="f.calculation">自动计算</small></label><ModelFieldValue ref="fieldRefs" :before-row-change="beforeRowChange" :linked-file-records="linkedFileRecords" :field="f" :row-modes="evaluated.modes" :row-options="evaluated.options" :model-value="rendered[f.key]??null" :disabled="disabled" :mobile="mobile" :record-id="recordId" :run-id="runId" :task-id="taskId" :decision-id="decisionId" @update:model-value="(value,mutation)=>update(f.key,value,mutation)"/><small v-for="issue in issues.filter(i=>i.path===f.key)" :key="issue.path" class="field-error">{{issue.message}}</small><small v-if="f.help" class="field-help">{{f.help}}</small></template></div></template></div></div></template>
<style scoped>
.form-issue-summary{border:1px solid #efd4d8;background:var(--xhc-surface,#fff8f8);padding:14px 16px;border-radius:8px;margin-bottom:18px;color:#a44f5a;font-size:13px}.form-issue-summary strong{display:block;margin-bottom:6px}.form-issue-summary button{display:block;text-align:left;border:0;background:none;color:inherit;padding:8px 0;cursor:pointer;font:inherit}.form-link-status{font-size:12px;color:#5279ac;padding:9px 12px;background:var(--xhc-surface-subtle,#f0f5fd);border-radius:6px}.field-error{display:block;color:#ab4d5a;margin-top:6px}.has-error :deep(input),.has-error :deep(.data-picker){border-color:#c97984}.model-field{scroll-margin-block:150px}

.form-group-tabs{display:flex;gap:8px;overflow:auto;margin-bottom:20px;border-bottom:1px solid #e1e8f2}.form-group-tabs button{white-space:nowrap;padding:12px 18px;border:0;background:transparent;color:#8094b0;cursor:pointer}.form-group-tabs button.active{color:#426fc2;border-bottom:2px solid #426fc2}.form-group-heading{grid-column:1/-1;padding:12px 14px;background:#f3f7fc;border-left:3px solid #7697cc;color:#526e94;font-size:13px}.form-group-heading button{border:0;background:transparent;color:inherit;font:inherit;cursor:pointer;width:100%;text-align:left}

.form-runtime-buttons{display:flex;gap:10px;margin-bottom:10px}.form-runtime-buttons button{padding:8px 13px;color:#547ab7;border:1px solid #d8e4f5;border-radius:5px;background:#f6f9ff;cursor:pointer}.form-runtime-message{font-size:12px;padding:10px 14px;background:#eff5ff;color:#5578aa;border-radius:6px}.form-view-heading{margin-bottom:24px;border-bottom:1px solid #e3eaf3;padding-bottom:15px}.form-view-heading h3{font-size:18px;color:#3d5779;margin:0 0 9px}.form-view-heading p,.field-help{font-size:12px;color:#7d91aa;line-height:1.8}.field-help{display:block;margin-top:7px}.model-field.primary>label{color:#4c76b8;font-weight:600}.model-field.warning>label{color:#aa733d}.compact .model-input-grid{gap:14px 18px}.form-rule-error{padding:10px;color:#b15757;background:#fff4f4;font-size:12px}.labels-left .model-field:not(:has(h3)){display:grid;grid-template-columns:110px minmax(0,1fr);gap:8px}.labels-left .model-field>label{padding-top:10px}.labels-left .field-help{grid-column:2}@media print{.model-input-scroll{overflow:visible}.model-input-grid{min-width:0!important}.model-field{break-inside:avoid}button{display:none}}
.model-input-scroll{box-sizing:border-box;min-width:0;max-width:100%;overflow-x:auto;padding:3px;overscroll-behavior-x:contain}.model-input-grid{min-width:var(--form-min-width,0px);display:grid;grid-template-columns:repeat(var(--form-columns,2),minmax(0,1fr));gap:22px 24px}.model-input-grid>.model-field{grid-column:span var(--field-span,1);min-width:0;display:block;color:#5e718e;font-size:13px}.model-field>label{display:block;margin-bottom:9px}.model-input-grid em{font-style:normal;color:#c46767}.model-input-grid input,.model-input-grid select,.model-input-grid textarea{box-sizing:border-box;width:100%;min-height:40px;border:1px solid #dfe6ef;border-radius:6px;padding:10px 12px;background:white;color:#283b54;font:inherit;outline:none}.model-input-grid :is(input,select,textarea):focus{border-color:#748ce2;box-shadow:0 0 0 3px #4263eb10}.model-input-grid :disabled{background:#f7f9fc;color:#53647e;opacity:1}.model-input-grid input::placeholder{color:#a7b3c3}.model-input-grid textarea{resize:vertical}.model-mobile-fields :is(input,select,textarea){font-size:16px;min-height:46px}
.model-field>label{display:block;margin-bottom:9px}.model-field>label small{font-size:10px;color:#8c9cba;margin-left:7px}.model-section{font-size:14px;color:#4b678d;margin:12px 0 0;border-left:3px solid #7897d7;padding:5px 12px;background:#f4f7fd}.model-mobile-fields :deep(input),.model-mobile-fields :deep(select),.model-mobile-fields :deep(textarea){font-size:16px;min-height:46px}
/* Mobile forms fit the viewport. Only detail tables own a horizontal scroll area. */
.mobile-form{overflow-x:clip}.mobile-form>.model-input-grid{column-gap:12px}.mobile-form>.model-input-grid>.model-field{overflow-wrap:anywhere}.mobile-form.labels-left>.model-input-grid>.model-field{display:block}
.mobile-form :deep(input:not([type=checkbox]):not([type=radio])),.mobile-form :deep(select),.mobile-form :deep(textarea){min-width:0;max-width:100%}
.mobile-form :deep(.data-picker),.mobile-form :deep(.location-field),.mobile-form :deep(.attachment-field){min-width:0;max-width:100%;box-sizing:border-box}
.mobile-form :deep(.data-picker){flex-wrap:wrap}.mobile-form :deep(.picker-value){flex-basis:60px}.mobile-form :deep(.scan-input){flex-wrap:wrap}.mobile-form :deep(.scan-input input){flex-basis:70px}
.detail-row-form{overflow:visible;padding-block:0}.detail-row-form>.model-input-grid{gap:12px}.detail-row-form>.model-input-grid>.model-field{margin:0}
</style>
