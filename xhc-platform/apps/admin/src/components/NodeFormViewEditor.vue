<script setup lang="ts">
import {useDraftHistory} from '../../../../packages/shared/useDraftHistory'
import FormEditHistory from './FormEditHistory.vue'
import {ref,computed,watch,nextTick} from 'vue'
import {ElMessage} from 'element-plus'
import {devicePresentation,snapshotLayout,replaceDeviceLayout,type FormDevice} from '../../../../packages/shared/form-device-layout'
import {reportLayoutActivity} from '../../../../packages/shared/activity'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import type {FlowNode,FlowDefinition,FieldAccess} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import {blankPresentation,type FormPresentation} from '../../../../packages/shared/form-presentation'
import FormPresentationEditor from './FormPresentationEditor.vue'
interface View {id:string;name:string;version:number;published_version:number;definition:FormPresentation}
const emit=defineEmits<{sync:[updates:{id:string;config:FormPresentation}[]]}>()
const device=ref<FormDevice>('pc'),syncOpen=ref(false),syncBusy=ref(false),syncScope=ref<FormDevice|'both'>('pc'),syncTargets=ref<string[]>([]),syncError=ref('')
const node=defineModel<FlowNode>({required:true}),props=defineProps<{schema:ModelSchema;definition:FlowDefinition;disabled?:boolean}>(),auth=useAuth()
const dialog=ref(false),libraryOpen=ref(false),library=ref<View[]>([]),selected=ref<View>(),error=ref(''),busy=ref(false),loadFailed=ref(false),name=ref(''),id=ref(''),versions=ref<{version:number;name:string}[]>([]),historyVersion=ref<number>(),editing=ref<FormPresentation>(blankPresentation(props.schema))
const baseEditing=ref<FormPresentation>(blankPresentation(props.schema))
const deviceName=computed(()=>device.value==='pc'?'PC':'移动端')
const targets=computed(()=>[props.definition.application,...props.definition.nodes,props.definition.archive].filter((n):n is FlowNode=>!!n&&n.id!==node.value.id))
const editingModes=ref<Record<string,FieldAccess>>({})
const gestureActive=ref(false)
const edits=useDraftHistory(()=>dialog.value?{config:editing.value,modes:editingModes.value}:undefined,value=>{editing.value=value.config;editingModes.value=value.modes;reportLayoutActivity('change')},()=>busy.value||gestureActive.value)
function undo(){if(!busy.value&&!props.disabled&&!gestureActive.value)void edits.undo()}
function redo(){if(!busy.value&&!props.disabled&&!gestureActive.value)void edits.redo()}
function shortcuts(e:KeyboardEvent){if(!(e.ctrlKey||e.metaKey)||e.altKey||e.defaultPrevented||e.target instanceof Element&&e.target.closest('input,textarea,select,[contenteditable="true"]'))return;const key=e.key.toLowerCase();if(key==='z'||key==='y'){e.preventDefault();e.stopPropagation();key==='y'||e.shiftKey?redo():undo()}}
const mode=computed(()=>node.value.formView?.mode||'INHERIT')
let generation=0
const current=(token:number)=>dialog.value&&token===generation
const libraryPath=()=>'/admin/form-views?'+new URLSearchParams({modelId:props.definition.modelId,modelVersion:String(props.definition.modelVersion)})
function setEditing(value:FormPresentation,resetBase=true){if(resetBase)baseEditing.value=clone(value);editing.value=clone(devicePresentation(value,device.value==='mobile'));delete editing.value.mobileLayout}
function composed(){if(device.value==='mobile')return {...clone(baseEditing.value),mobileLayout:snapshotLayout(editing.value,props.schema)};return {...clone(editing.value),...(baseEditing.value.mobileLayout?{mobileLayout:clone(baseEditing.value.mobileLayout)}:{})}}
async function resolved(n:FlowNode){const binding=n.formView;if(binding?.mode==='TEMPLATE')return (await api<View>('/admin/form-views/'+binding.id+'/versions/'+binding.version)).definition;return binding?.mode==='CUSTOM'?binding.config!:props.schema.presentation||blankPresentation(props.schema)}
function openSync(){syncScope.value=device.value;syncTargets.value=[];syncError.value='';syncOpen.value=true}
async function sync(){
 if(syncBusy.value||props.disabled||!auth.can('flows:write')||!syncTargets.value.length)return
 const before=JSON.stringify(props.definition),ids=[...syncTargets.value],scope=syncScope.value;syncBusy.value=true;syncError.value=''
 try{
  const source=await resolved(node.value),selected=targets.value.filter(n=>ids.includes(n.id))
  const updates=await Promise.all(selected.map(async n=>({id:n.id,config:replaceDeviceLayout(await resolved(n),source,props.schema,scope)})))
  if(JSON.stringify(props.definition)!==before)throw new Error('流程草稿已变更，请重新选择同步节点')
  emit('sync',updates);reportLayoutActivity('change');syncOpen.value=false;ElMessage.success('已同步到 '+updates.length+' 个节点，将在当前流程版本自动保存并生效')
 }catch(e){syncError.value=(e as Error).message}finally{syncBusy.value=false}
}
function clone<T,>(value:T):T{return JSON.parse(JSON.stringify(value)) as T}
async function open(){
 if(props.disabled||!auth.can('flows:write'))return
 const token=++generation,binding=node.value.formView
 editingModes.value={...node.value.fields};error.value='';loadFailed.value=false;selected.value=undefined;versions.value=[];historyVersion.value=undefined;libraryOpen.value=false;library.value=[];name.value=node.value.name+' · 表单';id.value='view_'+crypto.randomUUID().replaceAll('-','').slice(0,12);setEditing(binding?.config||props.schema.presentation||blankPresentation(props.schema));dialog.value=true;busy.value=true
 try{
  const results=await Promise.allSettled([api<View[]>(libraryPath()),binding?.mode==='TEMPLATE'&&binding.id?api<View>('/admin/form-views/'+binding.id+'/versions/'+binding.version):Promise.resolve(undefined)])
  if(!current(token))return
  if(results[0].status==='fulfilled')library.value=results[0].value;else error.value='模板库加载失败：'+(results[0].reason as Error).message
  if(results[1].status==='fulfilled'){if(results[1].value)setEditing(results[1].value.definition)}else{loadFailed.value=true;error.value='节点绑定模板加载失败，请关闭后重试。'}
 }finally{if(current(token)){busy.value=false;await nextTick();edits.reset()}}
}
function apply(){if(busy.value||loadFailed.value||props.disabled)return;node.value.fields={...editingModes.value};node.value.formView={mode:'CUSTOM',config:composed()};dialog.value=false}
async function inherit(){if(props.disabled)return;busy.value=true;try{const current=clone(await resolved(node.value));if(device.value==='pc'){node.value.formView=current.mobileLayout?{mode:'CUSTOM',config:{...clone(props.schema.presentation||blankPresentation(props.schema)),mobileLayout:current.mobileLayout}}:{mode:'INHERIT'}}else{delete current.mobileLayout;node.value.formView={mode:'CUSTOM',config:current}}}catch(e){ElMessage.error((e as Error).message)}finally{busy.value=false}}

async function pick(view:View){const token=++generation;historyVersion.value=undefined;busy.value=true;error.value='';try{const [draft,history]=await Promise.all([api<View>('/admin/form-views/'+view.id),api<{version:number;name:string}[]>('/admin/form-views/'+view.id+'/versions')]);if(!current(token))return;selected.value=draft;id.value=view.id;name.value=draft.name;setEditing(draft.definition,false);versions.value=history;loadFailed.value=false}catch(e){if(current(token))error.value=(e as Error).message}finally{if(current(token))busy.value=false}}
async function save(){const token=generation;busy.value=true;error.value='';try{const result=await api<View>('/admin/form-views'+(selected.value?'/'+selected.value.id:''),{method:selected.value?'PUT':'POST',body:JSON.stringify(selected.value?{name:name.value,version:selected.value.version,definition:composed()}:{id:id.value,name:name.value,modelId:props.definition.modelId,modelVersion:props.definition.modelVersion,definition:composed()})});if(!current(token))return;selected.value=result;library.value=await api(libraryPath())}catch(e){if(current(token))error.value=(e as Error).message}finally{if(current(token))busy.value=false}}
async function publish(){if(!selected.value)return;await save();if(error.value||!dialog.value)return;const token=generation;busy.value=true;error.value='';try{const result=await api<View>('/admin/form-views/'+selected.value.id+'/publish',{method:'POST',body:JSON.stringify({version:selected.value.version})});if(!current(token))return;node.value.fields={...editingModes.value};node.value.formView=device.value==='mobile'?{mode:'CUSTOM',config:composed()}:{mode:'TEMPLATE',id:result.id,version:result.published_version};dialog.value=false}catch(e){if(current(token))error.value=(e as Error).message}finally{if(token===generation)busy.value=false}}
async function version(){if(!selected.value||!historyVersion.value)return;const token=++generation;busy.value=true;error.value='';try{const v=await api<View>('/admin/form-views/'+selected.value.id+'/versions/'+historyVersion.value);if(current(token)){setEditing(v.definition,false);name.value=v.name}}catch(e){if(current(token))error.value=(e as Error).message}finally{if(current(token))busy.value=false}}
function newTemplate(){selected.value=undefined;versions.value=[];historyVersion.value=undefined;id.value='view_'+crypto.randomUUID().replaceAll('-','').slice(0,12);name.value=node.value.name+' · 表单'}
async function bind(){if(busy.value||!selected.value?.published_version)return;busy.value=true;error.value='';try{const version=historyVersion.value||selected.value.published_version;if(device.value==='mobile'){const result=await api<View>('/admin/form-views/'+selected.value.id+'/versions/'+version);setEditing(result.definition,false);node.value.formView={mode:'CUSTOM',config:composed()}}else if(baseEditing.value.mobileLayout){const result=await api<View>('/admin/form-views/'+selected.value.id+'/versions/'+version);node.value.formView={mode:'CUSTOM',config:{...clone(result.definition),mobileLayout:clone(baseEditing.value.mobileLayout)}}}else node.value.formView={mode:'TEMPLATE',id:selected.value.id,version};node.value.fields={...editingModes.value};dialog.value=false}catch(e){error.value=(e as Error).message}finally{busy.value=false}}

watch(()=>node.value.id,()=>{generation++;dialog.value=false;busy.value=false;syncOpen.value=false})
watch(dialog,value=>{if(!value){generation++;busy.value=false}})
defineExpose({open})
</script>
<template>
 <div class="node-view"><div class="node-device-select" role="group" aria-label="节点表单设备"><button type="button" :class="{active:device==='pc'}" :aria-pressed="device==='pc'" @click="device='pc'">PC 表单</button><button type="button" :class="{active:device==='mobile'}" :aria-pressed="device==='mobile'" @click="device='mobile'">移动端表单</button></div><div class="binding-card"><span>当前节点 · {{deviceName}} 表单</span><b>{{mode==='INHERIT'?'继承建模 V'+definition.modelVersion:device==='mobile'&&mode==='CUSTOM'&&!node.formView?.config?.mobileLayout?'沿用 PC 表单布局':mode==='CUSTOM'?'本节点独立配置':'独立模板版本'}}</b><p v-if="mode==='TEMPLATE'">{{node.formView?.id}} · V{{node.formView?.version}}</p><p v-else-if="mode==='INHERIT'">使用流程绑定的已发布表单；切换版本请点顶部“更新建模”。</p><p v-else>调整当前设备的布局、字段排列与展示样式。</p></div><div class="node-view-actions"><el-button type="primary" plain :disabled="disabled||busy" @click="open">设计节点表单</el-button><el-button v-if="mode!=='INHERIT'" :disabled="disabled||busy" @click="inherit">{{device==='mobile'?'沿用 PC 表单':'恢复继承'}}</el-button><el-button :disabled="disabled||busy||!targets.length" @click="openSync">同步到其他节点</el-button></div><p class="node-view-note">同步布局、样式、字段排列与留白。字段权限、联动和 JS 按节点原配置执行。</p></div>
 <el-dialog v-model="syncOpen" title="同步节点表单" width="min(620px,94vw)" append-to-body :close-on-click-modal="false" :close-on-press-escape="!syncBusy" :show-close="!syncBusy">
  <p class="node-sync-source">来源：<b>{{node.name}}</b></p><el-alert v-if="syncError" :title="syncError" type="error" :closable="false"/>
  <fieldset class="node-sync-fields" :disabled="syncBusy||disabled"><legend>同步设备</legend><el-radio-group v-model="syncScope" aria-label="同步设备"><el-radio-button value="pc">仅 PC</el-radio-button><el-radio-button value="mobile">仅移动端</el-radio-button><el-radio-button value="both">PC 和移动端</el-radio-button></el-radio-group><div class="node-sync-target-heading"><b>同步到节点</b><el-button link type="primary" @click="syncTargets=syncTargets.length===targets.length?[]:targets.map(n=>n.id)">{{syncTargets.length===targets.length?'取消全选':'全选'}}</el-button></div><el-checkbox-group v-model="syncTargets" class="node-sync-targets" aria-label="同步目标节点"><el-checkbox v-for="n in targets" :key="n.id" :value="n.id">{{n.name}}<small>{{n.id==='napplication'?'申请':n.id==='narchive'?'归档':'审批 / 办理'}}</small></el-checkbox></el-checkbox-group></fieldset>
  <template #footer><span class="node-sync-count">已选 {{syncTargets.length}} 个节点</span><el-button :disabled="syncBusy" @click="syncOpen=false">取消</el-button><el-button type="primary" :loading="syncBusy" :disabled="disabled||!syncTargets.length" @click="sync">同步到所选节点</el-button></template>
 </el-dialog>
 <el-dialog v-model="dialog" title="节点表单工作台" class="node-form-dialog" append-to-body fullscreen :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy" destroy-on-close>
  <template #header><div class="node-studio-heading"><div class="node-studio-mark">▤</div><div><h2>节点表单工作台 <span>{{node.name}} · {{deviceName}} 表单</span></h2><p>模型 {{definition.modelId}} · V{{definition.modelVersion}} · 独立设计当前节点的表单展示</p></div><div class="node-form-history" @keydown="shortcuts"><FormEditHistory :can-undo="edits.canUndo.value" :can-redo="edits.canRedo.value" :disabled="busy||loadFailed||disabled||gestureActive||edits.restoring.value" @undo="undo" @redo="redo"/></div><button type="button" class="node-library-toggle" :disabled="busy" @click="libraryOpen=!libraryOpen">{{libraryOpen?'收起模板库':'公共模板库'}}</button></div></template>
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <section v-if="libraryOpen" class="node-template-library"><aside><b>可复用模板</b><button type="button" class="new-template" :disabled="busy" @click="newTemplate">＋ 将当前配置另存为模板</button><button v-for="v in library" :key="v.id" type="button" class="template-item" :class="{active:selected?.id===v.id}" :disabled="busy" @click="pick(v)">{{v.name}}<small>{{v.published_version?'已发布 V'+v.published_version:'草稿'}}</small></button></aside><div><div class="view-template-name"><label>模板名称<el-input v-model="name" :disabled="busy" maxlength="100" placeholder="模板名称"/></label><label>模板标识<el-input v-model="id" :disabled="busy||!!selected" maxlength="40" placeholder="模板标识"/></label></div><div v-if="selected&&versions.length" class="template-history"><label>历史版本<select v-model="historyVersion" :disabled="busy" @change="version"><option :value="undefined">选择历史版本</option><option v-for="v in versions" :key="v.version" :value="v.version">V{{v.version}} · {{v.name}}</option></select></label></div><p>载入模板后可应用为本节点独立配置；绑定已发布版本会使用该版本快照。</p></div></section>

  <fieldset v-if="dialog" class="node-editor-lock" @input.capture="edits.input" @pointerdown.capture="edits.boundary" @keydown="shortcuts" :disabled="busy||loadFailed" :aria-busy="busy"><FormPresentationEditor @gesture="gestureActive=$event" v-model="editing" :schema="schema" :design-device="device" :field-modes="editingModes" workflow-context :workflow-logic="definition.formLogic" @field-mode="(key,mode)=>editingModes[key]=mode" :disabled="busy||loadFailed"/></fieldset>
  <template #footer><div class="node-studio-footer"><span>应用后自动保存并在当前流程版本生效；取消不会改变当前节点。</span><div><el-button :disabled="busy" data-audit="cancel" @click="dialog=false">取消</el-button><el-button v-if="libraryOpen&&auth.can('models:write')" :loading="busy" :disabled="loadFailed" @click="save">保存模板草稿</el-button><el-button v-if="libraryOpen&&selected?.published_version" :disabled="busy||loadFailed" @click="bind">{{device==='mobile'?'采用已发布布局':'绑定已发布版本'}}</el-button><el-button v-if="libraryOpen&&selected&&auth.can('models:publish')" :loading="busy" :disabled="loadFailed" @click="publish">发布模板并绑定</el-button><el-button type="primary" :disabled="busy||loadFailed" @click="apply">应用为本节点独立配置</el-button></div></div></template>
 </el-dialog>
</template>
<style scoped>
.binding-card{padding:18px;background:#f6f9fe;border:1px solid #e1e9f5;border-radius:8px;margin:16px 0}.binding-card span{font-size:11px;color:#8a9fbb}.binding-card b{display:block;margin:10px 0;font-size:15px;color:#59759d}.binding-card p,.node-view-note{font-size:11px;color:#8b9fba;line-height:1.8}.node-view-note{margin-top:16px}.node-studio-heading{display:flex;align-items:center;gap:13px;padding:5px 9px}.node-studio-mark{display:grid;place-items:center;width:40px;height:40px;border-radius:9px;background:#edf3fe;color:#6688c4;font-size:23px}.node-studio-heading h2{font-size:18px;color:#304b70;margin:0 0 7px}.node-studio-heading h2 span{font-size:12px;color:#6483b3;background:#f0f4fb;border:1px solid #dfe8f6;padding:4px 9px;border-radius:4px;margin-left:12px;font-weight:400}.node-studio-heading p{font-size:11px;color:#8a9db7;margin:0}.node-library-toggle{margin-left:0;margin-right:25px;padding:8px 14px;border:1px solid #dce5f2;border-radius:5px;color:#6081b5;font-size:12px;cursor:pointer}.node-form-history{margin-left:auto;flex:none}.node-editor-lock{border:0;padding:0;margin:0;flex:1;min-height:0;min-width:0;display:flex;flex-direction:column}.node-template-library{display:grid;grid-template-columns:300px minmax(0,1fr);gap:24px;padding:16px 24px;background:#f8faff;border-bottom:1px solid #e1e9f4;max-height:200px;overflow:auto;flex:none}.node-template-library aside{overflow:auto;font-size:12px;border-right:1px solid #e2eaf5;padding-right:20px}.node-template-library p{font-size:11px;color:#879dbb}.template-item{display:block;width:100%;text-align:left;padding:9px;border:1px solid #e2eaf5;border-radius:5px;margin:6px 0;font-size:12px;color:#6d84a5;cursor:pointer;background:#fff}.template-item.active{border-color:#8ba5d4;background:#eef4ff}.template-item small{margin-left:12px;font-size:10px;color:#93a5bd}.new-template{display:block;font-size:11px;color:#5b80bd;padding:10px 0;text-align:left;cursor:pointer}.view-template-name{display:grid;grid-template-columns:1.4fr 1fr;gap:12px;font-size:11px;color:#7c91ae}.view-template-name label{display:grid;gap:6px}.template-history{margin-top:12px;font-size:11px;color:#7c91ae}.template-history select{margin-left:15px;border:1px solid #dae4f1;border-radius:4px;padding:7px;font-size:11px}.node-studio-footer{display:flex;justify-content:space-between;align-items:center;gap:12px}.node-studio-footer>span{font-size:11px;color:#8e9fb7}.node-studio-footer>div{display:flex;gap:8px}.node-studio-footer .el-button{margin:0}@media(max-width:1150px){.node-studio-footer>span{display:none}}
</style>
<style>
.el-dialog.node-form-dialog{display:flex;flex-direction:column;padding:0;height:100dvh;overflow:hidden}.node-form-dialog>.el-dialog__header{flex:none;padding:10px 16px;border-bottom:1px solid #e2e9f3;margin:0}.node-form-dialog>.el-dialog__body{flex:1;min-height:0;display:flex;flex-direction:column;padding:8px 12px;background:#f4f7fb}.node-form-dialog>.el-dialog__footer{padding:10px 16px;border-top:1px solid #e2e9f3;flex:none;background:#fff}.node-form-dialog .view-designer{min-height:0;height:100%}
</style>

<style>.node-form-dialog .presentation-editor{background:white;border:1px solid #dfe7f2;border-radius:10px;overflow:hidden}.node-form-dialog .view-designer{border:0;border-top:1px solid #e4ebf4}@media(max-width:950px){.node-form-dialog>.el-dialog__body{padding:12px}}</style>

<style>
/* The editor fills the available height; its canvas scrolls independently. */
.node-form-dialog .presentation-editor{flex:1;height:0;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto minmax(0,1fr)}
.node-form-dialog .presentation-toolbar{grid-column:2;grid-row:1;padding:5px 12px;gap:8px}
.node-form-dialog .presentation-toolbar>span{display:none}
.node-form-dialog .presentation-editor>.el-tabs{grid-column:1;grid-row:1;padding:0 12px;min-width:0}
.node-form-dialog .presentation-editor>.view-designer,.node-form-dialog .presentation-panel{grid-column:1/-1;grid-row:2;height:auto;min-height:0}
.node-form-dialog .view-layout-bar{padding:7px 12px}
.node-form-dialog .form-spacing-control{padding:7px 12px}
.node-form-dialog .form-spacing-control small{display:none}
.node-form-dialog .view-sheet-scroll{padding:14px}
@media(max-width:1050px){.node-form-dialog .presentation-editor{display:flex;height:0}.node-form-dialog .presentation-toolbar{flex:none}.node-form-dialog .view-designer{flex:1}}
</style>

<style scoped>
.node-device-select{display:flex;background:var(--el-fill-color-light);padding:4px;border-radius:8px;margin-top:14px;gap:4px}.node-device-select button{flex:1;padding:9px 6px;font-size:12px;border-radius:5px;color:var(--el-text-color-secondary);cursor:pointer}.node-device-select button.active{background:var(--el-bg-color);color:var(--el-color-primary);box-shadow:0 1px 4px #21345212}.node-view-actions{display:flex;flex-wrap:wrap;gap:8px}.node-view-actions .el-button{margin:0}.node-sync-fields{border:0;padding:0;margin:16px 0}.node-sync-fields legend{margin-bottom:12px;font-size:12px}.node-sync-source{font-size:13px}.node-sync-target-heading{display:flex;justify-content:space-between;align-items:center;margin:24px 0 8px;font-size:13px}.node-sync-targets{display:flex;flex-direction:column;max-height:320px;overflow:auto;gap:4px}.node-sync-targets .el-checkbox{margin:0;padding:9px 12px;height:auto;min-height:42px;border:1px solid var(--el-border-color-lighter);border-radius:6px}.node-sync-targets small{margin-left:12px;color:var(--el-text-color-secondary);font-size:11px}.node-sync-count{float:left;font-size:12px;color:var(--el-text-color-secondary);line-height:32px}
</style>
