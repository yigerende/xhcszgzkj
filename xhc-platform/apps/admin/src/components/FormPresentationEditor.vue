<script setup lang="ts">
import {computed,ref,watch,nextTick} from 'vue'
import {blankPresentation,type FormPresentation} from '../../../../packages/shared/form-presentation'
import type {ModelSchema,RecordData} from '../../../../packages/shared/model-api'
import type {FieldAccess} from '../../../../packages/shared/flow-api'
import ModelFields from '../../../../packages/shared/ModelFields.vue'
import FormEventsEditor from './FormEventsEditor.vue'
import FormRulesEditor from './FormRulesEditor.vue'
import DataLinksEditor from './DataLinksEditor.vue'
import FormLayoutDesigner from './FormLayoutDesigner.vue'
import FormStyleLibrary from './FormStyleLibrary.vue'
const model=defineModel<FormPresentation>({required:true}),props=defineProps<{schema:ModelSchema;designDevice?:'pc'|'mobile';fieldModes?:Record<string,FieldAccess>;disabled?:boolean;workflowLogic?:{rules:NonNullable<FormPresentation['rules']>;dataLinks:NonNullable<FormPresentation['dataLinks']>};workflowContext?:boolean}>()
const emit=defineEmits<{fieldMode:[key:string,mode:FieldAccess];gesture:[active:boolean]}>()
function normalized(value:FormPresentation){const current=JSON.parse(JSON.stringify(value||{})) as FormPresentation;const next={...blankPresentation(props.schema),...current,fields:{...current.fields},rules:current.rules||[],events:current.events||[],dataLinks:current.dataLinks||[]};for(const f of props.schema.fields)next.fields[f.key]||={};return next}
// Sparse published templates need a complete local buffer before the first render.
const config=ref(normalized(model.value))
let synchronized=JSON.stringify(config.value)
watch([()=>model.value,()=>props.schema],()=>{const next=normalized(model.value),serialized=JSON.stringify(next);synchronized=serialized;if(JSON.stringify(config.value)!==serialized)config.value=next},{deep:true,flush:'sync'})
watch(config,()=>{const serialized=JSON.stringify(config.value);if(serialized===synchronized)return;synchronized=serialized;model.value=JSON.parse(serialized)},{deep:true,flush:'sync'})
const eventsEditor=ref<InstanceType<typeof FormEventsEditor>>()
async function insertCode(){tab.value='events';await nextTick();eventsEditor.value?.insert()}
const tab=ref('layout'),mobile=ref(props.designDevice==='mobile'),sample=ref<RecordData>({})
const preview=computed(()=>({...props.schema,presentation:props.workflowLogic?{...config.value,...props.workflowLogic}:config.value,fields:props.schema.fields.filter(f=>props.fieldModes?.[f.key]!=='HIDDEN').map(f=>({...f,readOnly:f.readOnly||props.fieldModes?.[f.key]==='READ',required:f.required||props.fieldModes?.[f.key]==='REQUIRED'}))}))
</script>
<template>
 <div class="presentation-editor">
  <div class="presentation-toolbar"><FormStyleLibrary v-model="config" :schema="preview" :disabled="disabled"/><button v-if="designDevice!=='mobile'" type="button" :disabled="disabled" @click="insertCode">＋ 插入 JS 代码块</button><span>布局中右键字段可设置查看、编辑、必填</span></div><el-tabs v-model="tab"><el-tab-pane name="layout" label="布局与字段"/><el-tab-pane v-if="!workflowContext" name="rules" label="条件联动"/><el-tab-pane v-if="!workflowContext" name="dataLinks" label="数据联动"/><el-tab-pane v-if="designDevice!=='mobile'" name="events" label="JS 代码块与事件"/><el-tab-pane name="preview" label="交互预览"/></el-tabs>
  <FormLayoutDesigner @gesture="emit('gesture',$event)" v-if="tab==='layout'" v-model="config" :schema="schema" :field-modes="fieldModes" :design-device="designDevice" :disabled="disabled" @field-mode="(key,mode)=>emit('fieldMode',key,mode)"/>
  <div v-else class="presentation-panel">
   <FormRulesEditor v-if="tab==='rules'" v-model="config.rules!" :schema="schema"/>
   <DataLinksEditor v-else-if="tab==='dataLinks'" v-model="config.dataLinks!" :schema="schema"/>
   <FormEventsEditor ref="eventsEditor" v-else-if="tab==='events'" v-model="config.events!" :schema="schema"/>
   <template v-else><div class="preview-toolbar"><el-radio-group v-model="mobile"><el-radio-button :value="false">电脑</el-radio-button><el-radio-button :value="true">手机</el-radio-button></el-radio-group><span>模拟数据不保存；按节点字段权限预览，员工实际权限以服务端为准。</span></div><div class="view-preview" :class="{phone:mobile}"><ModelFields continuous v-model="sample" :schema="preview" :mobile="mobile"/></div></template>
  </div>
 </div>
</template>
<style scoped>
.presentation-toolbar{flex-wrap:wrap;display:flex;justify-content:flex-end;align-items:center;gap:16px;background:#f9fbfe;border-bottom:1px solid #e6edf6;padding:10px 20px;font-size:11px;color:#8b9eb8}.presentation-toolbar button{border:1px solid #d5e1f3;background:white;border-radius:5px;padding:7px 11px;color:#547cbb;cursor:pointer}.presentation-toolbar>span{margin-right:auto;order:-1}
.presentation-editor{display:flex;flex-direction:column;min-height:0;height:100%}.presentation-editor>.el-tabs{flex:none;padding:0 20px;background:#fff}.presentation-editor :deep(.el-tabs__header){margin:0}.presentation-panel{overflow:auto;padding:22px;flex:1;min-height:0}.preview-toolbar{display:flex;align-items:center;justify-content:space-between;gap:15px;margin:0 0 20px}.preview-toolbar>span{font-size:11px;color:#7a8ca5}.view-preview{background:white;border:1px solid #e2eaf4;padding:28px;border-radius:8px;max-width:1050px;margin:auto}.view-preview.phone{width:375px;max-width:100%;border:8px solid #e6ecf5;border-radius:24px;min-height:480px;padding:18px;box-sizing:border-box}
</style>
