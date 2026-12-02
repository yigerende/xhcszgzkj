<script setup lang="ts">
import {inject,computed,ref,onMounted,nextTick,defineAsyncComponent,watch} from 'vue'
import {formSandbox} from './form-sandbox'
const sandbox=inject(formSandbox,false)
import type {RowMutation} from './form-events'
import {restrict,formattedValue} from './form-presentation'
import type {ModelField,RecordData,Selection} from './model-api'
import {api,download,ApiError} from './api'
import LocationField from './LocationField.vue'
import DataPicker from './DataPicker.vue'
import ModelFields from './ModelFields.vue'
import DetailTools from './DetailTools.vue'
import HorizontalScrollBar from './HorizontalScrollBar.vue'
const props=defineProps<{linkedFileRecords?:Record<string,string>;beforeRowChange?:()=>Promise<void>;rowModes?:Record<string,string>;rowOptions?:Record<string,string[]>;field:ModelField;modelValue:RecordData[string];disabled?:boolean;mobile?:boolean;recordId?:string;runId?:string;taskId?:string;decisionId?:number}>(),emit=defineEmits<{'update:modelValue':[value:RecordData[string],mutation?:RowMutation]}>()
const ScanDialog=defineAsyncComponent(()=>import('./ScanDialog.vue'))
const scanning=ref(false)
const claimDeskScan=inject<()=>boolean>('claimDeskScan',()=>false)
onMounted(()=>{if(props.field.type==='text'&&props.field.scan&&!disabled.value&&claimDeskScan())scanning.value=true})
watch(()=>[props.disabled,props.field.readOnly,props.field.scan],()=>{if(props.disabled||props.field.readOnly||!props.field.scan)scanning.value=false})
function scanned(value:string){if(!disabled.value)emit('update:modelValue',value);scanning.value=false}
const locationRef=ref<{flush:()=>Promise<void>}>()
const rowRefs=ref<{flush:()=>Promise<void>}[]>([])
const changingRows=ref(false),batchBusy=ref(false),selectedRows=ref<number[]>([])
const detailEditing=computed(()=>props.field.config?.editing||{})
function totalColumn(f:ModelField){if(!['number','money'].includes(f.type))return '';const values=rows.value.map(r=>r[f.key]).filter((v):v is number=>typeof v==='number'&&Number.isFinite(v));return values.length?values.reduce((a,b)=>a+b,0).toLocaleString('zh-CN',{maximumFractionDigits:f.type==='money'?2:6}):'—'}
async function applyRows(value:RecordData[],kind?:'ADD'|'REMOVE',index?:number){if(disabled.value)throw new Error('明细不可编辑');await props.beforeRowChange?.();emit('update:modelValue',value,kind?{kind,index:index!}:undefined);await nextTick();await props.beforeRowChange?.();await flushInputs()}
async function copyRow(index:number){if(disabled.value||changingRows.value||batchBusy.value||rows.value.length>=100)return;const data:RecordData={};for(const f of rowSchema(index).fields)if(!f.readOnly&&!f.hidden&&!f.calculation&&f.key!==props.field.config?.selectionField)data[f.key]=JSON.parse(JSON.stringify(rows.value[index]![f.key]??null));changeRows(undefined,data)}
let rowOperation:Promise<void>|undefined,uploadOperation:Promise<void>|undefined
async function flushInputs(){await uploadOperation;for(const row of rowRefs.value)await row.flush()}
async function flush(){await locationRef.value?.flush();await rowOperation;await flushInputs()}
defineExpose({flush,flushInputs})
const error=ref(''),uploading=ref(false),files=computed(()=>Array.isArray(props.modelValue)?props.modelValue as Selection[]:[]),rows=computed(()=>Array.isArray(props.modelValue)?props.modelValue as RecordData[]:[])
const detailScroller=ref<HTMLElement>()
// Column geometry depends on labels/types only, so editing never shifts columns.
function detailWidth(field:ModelField){
 const text=(value:string)=>Array.from(value).reduce((n,c)=>n+(/[^\u0000-\u00ff]/.test(c)?(props.mobile?16:13):(props.mobile?8.5:7)),0)
 const typed:Record<string,number>={date:146,datetime:194,time:116,month:134,person:140,department:140,browser:160,reference:160,attachment:164,location:206,textarea:190,boolean:100}
 if(typed[field.type])return Math.max(typed[field.type]!,Math.min(220,text(field.label)+28))
 if(['select','multiselect'].includes(field.type))return Math.min(200,Math.max(112,text(field.label)+28,...field.options.map(option=>text(option)+38)))
 const numeric=['number','money'].includes(field.type)
 return Math.min(220,Math.max(numeric?90:106,text(field.label)+28,text('请输入'+field.label)+26+(numeric?18:0)))
}
const rowColumns=computed(()=>(props.field.config?.fields||[]).filter(f=>!rows.value.length||rows.value.some((_,i)=>props.rowModes?.[props.field.key+'['+i+'].'+f.key]!=='HIDDEN')))
const detailColumnWidths=computed(()=>rowColumns.value.map(detailWidth))
const detailColumnTracks=computed(()=>detailColumnWidths.value.map(width=>'minmax('+width+'px,1fr)').join(' '))
const selectionColumn=computed(()=>props.field.config?.fields?.find(f=>f.key===props.field.config?.selectionField))
function toggleRowChoice(option:string){const i=rows.value.findIndex(r=>r[selectionColumn.value!.key]===option);if(i>=0)changeRows(i);else changeRows(undefined,{[selectionColumn.value!.key]:option,...(props.field.config?.selectionTitle?{[props.field.config.selectionTitle]:option}:{})})}
const choices=computed(()=>Array.isArray(props.modelValue)?props.modelValue as string[]:[])
function toggleChoice(option:string){if(disabled.value)return;emit('update:modelValue',choices.value.includes(option)?choices.value.filter(x=>x!==option):[...choices.value,option])}
const disabled=computed(()=>props.disabled||props.field.readOnly||!!props.field.calculation||!!props.field.config?.unbound)
function update(e:Event){const value=(e.target as HTMLInputElement).value;emit('update:modelValue',value===''?null:['number','money'].includes(props.field.type)?Number(value):props.field.type==='boolean'?value==='true':value)}
async function upload(e:Event){
 const el=e.target as HTMLInputElement,file=el.files?.[0];if(!file||uploading.value||disabled.value)return
 error.value='';if(files.value.length>=10){error.value='最多 10 个附件';el.value='';return}if(file.size>10*1024*1024){error.value='单个附件最多 10 MB';el.value='';return}
 if(sandbox){emit('update:modelValue',[...files.value,{id:crypto.randomUUID(),label:file.name}]);el.value='';return}
 uploading.value=true
 const operation=(async()=>{const form=new FormData();form.append('file',file);const item=await api<Selection>('/files',{method:'POST',body:form});emit('update:modelValue',[...files.value,item]);await nextTick()})()
 uploadOperation=operation
 try{await operation}catch(e){error.value=(e as Error).message}finally{if(uploadOperation===operation)uploadOperation=undefined;uploading.value=false;el.value=''}
}
async function openFile(file:Selection){if(sandbox){error.value='测试附件仅记录文件名，未上传文件';return}error.value='';const source=props.linkedFileRecords?.[file.id];try{const query=new URLSearchParams();if(props.decisionId){query.set('decisionId',String(props.decisionId))}else if(props.runId){query.set('run',props.runId);if(props.taskId)query.set('taskId',props.taskId)}else if(props.recordId)query.set('record',props.recordId);else if(source)query.set('record',source);try{await download('/files/'+file.id+'?'+query,file.label)}catch(e){if(source&&e instanceof ApiError&&e.status===404&&(props.recordId||props.runId))await download('/files/'+file.id+'?'+new URLSearchParams({record:source}),file.label);else throw e}}catch(e){error.value=(e as Error).message}}

function rowSchema(index:number){return {titleField:'',columns:Math.min(props.field.config?.fields?.length||1,4),fields:(props.field.config?.fields||[]).filter(f=>props.rowModes?.[props.field.key+'['+index+'].'+f.key]!=='HIDDEN').map(f=>{const mode=restrict(f.readOnly?'READ':'EDIT',props.rowModes?.[props.field.key+'['+index+'].'+f.key]||'EDIT');return {...f,options:props.rowOptions?.[props.field.key+'['+index+'].'+f.key]||f.options,readOnly:mode==='READ'||f.key===props.field.config?.selectionField,required:f.required||mode==='REQUIRED'}})}}
function rowChange(index:number,value:RecordData){const next=[...rows.value];next[index]=value;emit('update:modelValue',next)}
function changeRows(index?:number,initial:RecordData={}){
 if(disabled.value||changingRows.value||batchBusy.value)return
 changingRows.value=true;error.value=''
 const operation=(async()=>{await props.beforeRowChange?.();const current=rows.value;selectedRows.value=[];if(index===undefined){if(current.length>=100)return;emit('update:modelValue',[...current,initial],{kind:'ADD',index:current.length})}else if(index<current.length)emit('update:modelValue',current.filter((_,n)=>n!==index),{kind:'REMOVE',index});await nextTick()})()
 rowOperation=operation;void operation.catch(e=>{error.value=(e as Error).message}).finally(()=>{if(rowOperation===operation)rowOperation=undefined;changingRows.value=false})
}
</script>
<template>
<DataPicker v-if="['browser','person','department','reference'].includes(field.type)" :field="field" :model-value="modelValue" :disabled="disabled" :mobile="mobile" @update:model-value="emit('update:modelValue',$event)"/>
<LocationField ref="locationRef" v-else-if="field.type==='location'" :model-value="modelValue" :disabled="disabled" :label="field.label" @update:model-value="emit('update:modelValue',$event)"/>
<div v-else-if="field.type==='attachment'" class="attachment-field"><div v-for="(file,i) in files" :key="file.id" class="attachment-item"><button type="button" @click="openFile(file)">{{file.label}}</button><button v-if="!disabled" type="button" :aria-label="'移除附件 '+file.label" @click="emit('update:modelValue',files.filter((_,n)=>n!==i))">移除</button></div><label v-if="!disabled" class="attachment-upload">{{uploading?'上传中…':'＋ 上传附件'}}<input type="file" :aria-label="'上传'+field.label" accept=".pdf,.png,.jpg,.jpeg,.txt,.csv,.xlsx,.docx" :disabled="uploading" @change="upload"/></label><small>单个文件不超过 10 MB，最多 10 个</small><p v-if="error" role="alert">{{error}}</p></div>
<div v-else-if="field.type==='subtable'" class="detail-table" :class="{mobile,'freeze-first':detailEditing.freezeFirstColumn}"><div v-if="selectionColumn" class="detail-choices"><b>{{field.label}} · 已选 {{rows.length}} 项</b><div class="field-multi-options"><label v-for="option in selectionColumn.options" :key="option"><input type="checkbox" :checked="rows.some(r=>r[selectionColumn!.key]===option)" :disabled="disabled||changingRows" @change="toggleRowChoice(option)"/><span>{{option}}</span></label></div></div><DetailTools v-if="!disabled" :field="field" :rows="rows" :selected="selectedRows" :disabled="disabled||changingRows" :mobile="mobile" :row-modes="rowModes" :apply="applyRows" @clear-selection="selectedRows=[]" @busy="batchBusy=$event"/><div ref="detailScroller" v-if="rows.length" class="detail-rows-scroll" tabindex="0" :aria-label="field.label+'明细，可左右滑动'"><div class="detail-rows" :style="{'--detail-columns':Math.max(rowColumns.length,1),'--detail-tracks':detailColumnTracks,'--detail-min-width':(detailColumnWidths.reduce((sum,width)=>sum+width,0)+Math.max(0,rowColumns.length-1)*12+100)+'px'}"><div v-if="rows.length" class="detail-column-head" aria-hidden="true"><span>明细</span><div><b v-for="column in rowColumns" :key="column.key">{{column.label}}<em v-if="column.required"> *</em></b></div></div><article :data-detail-row="i" v-for="(row,i) in rows" :key="i"><header><input v-if="detailEditing.bulkDelete&&!disabled" v-model="selectedRows" type="checkbox" :value="i" :disabled="changingRows||batchBusy" :aria-label="'选择第 '+(i+1)+' 行'"/><button v-if="detailEditing.copyRows&&!disabled" type="button" :disabled="changingRows||batchBusy||rows.length>=100" @click="copyRow(i)">复制</button><b>{{selectionColumn?row[selectionColumn.key]:'明细 '+(i+1)}}</b><button v-if="!disabled" type="button"  :disabled="changingRows||batchBusy" @click="changeRows(i)">移除此行</button></header><ModelFields ref="rowRefs" :row-columns="rowColumns" :schema="rowSchema(i)" :model-value="row" :disabled="disabled||changingRows||batchBusy" :mobile="mobile" :record-id="recordId" :run-id="runId" :task-id="taskId" :decision-id="decisionId" @update:model-value="rowChange(i,$event)"/></article><div v-if="detailEditing.totals&&rows.length" class="detail-column-head detail-totals"><span>小计</span><div><b v-for="f in rowColumns" :key="f.key">{{totalColumn(f)}}</b></div></div></div></div><HorizontalScrollBar v-if="rows.length" :target="detailScroller" :label="field.label+'横向滚动'"/><button v-if="!disabled&&!selectionColumn" type="button" class="add-detail" :disabled="rows.length>=100||changingRows||batchBusy" @click="changeRows()">＋ 添加明细</button><p v-if="changingRows" role="status">正在处理明细…</p><p v-if="error" role="alert">{{error}}</p><p v-if="!rows.length&&disabled">暂无明细</p></div>
<div v-else-if="disabled &amp;&amp; field.format &amp;&amp; field.format!=='default'" class="formatted-value">{{formattedValue(field,modelValue)}}</div>
<textarea v-else-if="field.type==='textarea'" :value="String(modelValue??'')" :disabled="disabled" maxlength="4000" rows="4" :aria-label="field.label" @input="update"/>
<div v-else-if="field.type==='multiselect'" class="field-multi-options"><label v-for="o in field.options" :key="o"><input type="checkbox" :checked="choices.includes(o)" :disabled="disabled" @change="toggleChoice(o)"/><span>{{o}}</span></label></div>
<select v-else-if="field.type==='select'||field.type==='boolean'" :value="String(modelValue??'')" :disabled="disabled" :aria-label="field.label" @change="update"><option value="">{{field.config?.unbound?'选项待配置':'请选择'}}</option><template v-if="field.type==='boolean'"><option value="true">是</option><option value="false">否</option></template><option v-for="o in field.options" v-else :key="o" :value="o">{{o}}</option></select>
<div v-else-if="field.type==='text' &amp;&amp; field.scan" class="scan-input"><input :value="modelValue??''" :disabled="disabled" type="text" maxlength="200" :aria-label="field.label" :placeholder="'输入或扫码'+field.label" @input="update" @keydown.enter.prevent/><button v-if="!disabled" type="button" class="scan-trigger" :aria-label="'扫码录入'+field.label" @click="scanning=true"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 8v8m3-8v8m4-8v8m3-8v8M3 12h18"/></svg><span>扫码</span></button><ScanDialog v-if="scanning &amp;&amp; !disabled" :config="field.scan" :label="field.label" @close="scanning=false" @confirm="scanned"/></div>
<input v-else :value="modelValue??''" :disabled="disabled" :type="field.type==='datetime'?'datetime-local':['date','time','month'].includes(field.type)?field.type:['number','money'].includes(field.type)?'number':'text'" :min="field.type==='money'?0:undefined" :max="['number','money'].includes(field.type)?999999999999.99:undefined" :inputmode="['number','money'].includes(field.type)?'decimal':undefined" :step="field.type==='money'?'0.01':field.type==='number'?'0.000001':undefined" maxlength="200" :aria-label="field.label" :placeholder="field.calculation?'自动计算':'请输入'+field.label" @input="update"/>
</template>
<style scoped>
.detail-choices{padding:6px 4px 18px}.detail-choices>b{font-size:13px;color:#425775}.detail-choices label{padding:9px 12px;border:1px solid #dce5f2;border-radius:7px;background:white;min-height:24px}.detail-choices label:has(:checked){background:#edf3ff;border-color:#7799e7;color:#315fbd}.field-multi-options{display:flex;flex-wrap:wrap;gap:8px 16px;padding:8px 0}.field-multi-options label{display:inline-flex;align-items:center;gap:7px;cursor:pointer;font-size:13px}.field-multi-options input[type=checkbox]{width:16px;min-height:16px;height:16px;margin:0;accent-color:#4263eb}

.scan-input{display:flex;gap:8px;align-items:stretch;min-width:0}.scan-input input{min-width:0;flex:1}.scan-trigger{display:flex;align-items:center;gap:5px;white-space:nowrap;border:1px solid #d9e3f3;border-radius:6px;background:#f4f7fd;color:#3965ba;padding:8px 11px;cursor:pointer;font:inherit;font-size:12px}.scan-trigger:hover{background:#e9f1ff}.scan-trigger svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}

.formatted-value{padding:10px 12px;background:#f7f9fc;border:1px solid #dfe6ef;border-radius:6px;min-height:40px;box-sizing:border-box;color:#53647e}

input:not([type=file]),textarea,select{box-sizing:border-box;width:100%;min-height:40px;border:1px solid #dfe6ef;border-radius:6px;padding:10px 12px;background:white;color:#283b54;font:inherit;outline:none}input:focus,textarea:focus,select:focus{border-color:#748ce2;box-shadow:0 0 0 3px #4263eb10}:disabled{background:#f7f9fc!important;color:#53647e;opacity:1}input::placeholder{color:#a7b3c3}textarea{resize:vertical}.attachment-field{border:1px dashed #cbd7e9;border-radius:7px;padding:12px}.attachment-field small{display:block;color:#98a8bf;font-size:11px;margin-top:10px}.attachment-field p{color:#b35864;font-size:12px}.attachment-item{display:flex;justify-content:space-between;gap:10px;margin-bottom:8px}.attachment-item button{border:0;background:none;color:#5478bf;text-align:left;overflow-wrap:anywhere;font:inherit;font-size:12px;cursor:pointer}.attachment-upload{position:relative;display:inline-block;padding:8px 13px;background:#edf3ff;color:#4d70be;border-radius:5px;font-size:12px;cursor:pointer}.attachment-upload input{position:absolute;inset:0;opacity:0;cursor:pointer;width:100%}.detail-table{min-width:0;max-width:100%;border:0;padding:0;background:transparent}.detail-table article{padding:14px;background:white;border:1px solid #e7edf6;border-radius:5px;margin-bottom:12px}.detail-table header{display:flex;justify-content:space-between;margin-bottom:16px;color:#7b8fae;font-size:12px}.detail-table button{border:0;background:none;color:#5478bf;cursor:pointer;font:inherit;font-size:12px}.detail-table button:disabled{opacity:.5}.detail-table>.add-detail{display:inline-flex;align-items:center;width:auto;min-height:32px;margin-top:6px;padding:4px 8px;border-radius:5px;text-align:left}.detail-table>.add-detail:hover:not(:disabled){background:var(--fs-soft,#f2f6fc)}.detail-table>.add-detail:focus-visible{outline:2px solid var(--fs-accent,#4263eb);outline-offset:2px}.mobile.detail-table>.add-detail{min-height:40px}.mobile.detail-table article{padding:12px}

.detail-rows-scroll{max-width:100%;min-width:0;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:none!important;border:1px solid var(--fs-border,#e1e8f3);border-radius:var(--fs-radius,6px)}
.detail-rows-scroll::-webkit-scrollbar{display:none!important;height:0!important}
.detail-rows-scroll:empty{display:none}.detail-rows-scroll:focus-visible{outline:2px solid var(--fs-accent,#4263eb);outline-offset:2px}
.detail-rows{min-width:var(--detail-min-width)}
.detail-column-head,.detail-table .detail-rows>article{display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;padding:12px;margin:0;border:0;border-radius:0;box-sizing:border-box}
.detail-column-head{background:var(--fs-soft,#f2f6fc);color:var(--fs-ink,#53647e);font-size:12px;border-bottom:1px solid var(--fs-border,#e1e8f3)}
.detail-column-head>div{display:grid;grid-template-columns:var(--detail-tracks);gap:12px}.detail-column-head b{font-weight:500;overflow-wrap:anywhere}.detail-column-head em{font-style:normal;color:#bd6161}
.detail-table .detail-rows>article+article{border-top:1px solid var(--fs-border,#e1e8f3)}
.detail-table .detail-rows>article>header{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:8px;min-width:0;margin:0;padding:0;border:0;overflow-wrap:anywhere}
.detail-table .detail-rows>article>header>b{font-weight:500}.detail-table .detail-rows>article>header>button{padding:0;font-size:11px}
@media print{.detail-rows-scroll{overflow:visible}.detail-rows{min-width:0}}
</style>
<style scoped>.detail-tools{margin:0 0 6px}.detail-rows>article>header input[type=checkbox]{width:18px;height:18px;min-height:18px;margin:0;accent-color:#426cbb}.detail-totals b{font-variant-numeric:tabular-nums}.freeze-first :deep(.detail-row-form .model-field:first-child),.freeze-first .detail-column-head>div>b:first-child{position:sticky;left:0;z-index:2;background:var(--fs-surface,#fff);box-shadow:5px 0 8px #1c35520b}.detail-table :deep(input[type=number]){text-align:right;font-variant-numeric:tabular-nums}</style>
