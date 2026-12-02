<script setup lang="ts">
import {ref,watch,onMounted,onBeforeUnmount} from 'vue'
import {ElMessageBox} from 'element-plus'
import {api} from '../../../../packages/shared/api'
import type {FlowDefinition,FlowFormLogic} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import type {FormPresentation} from '../../../../packages/shared/form-presentation'
import FormRulesEditor from './FormRulesEditor.vue'
import DataLinksEditor from './DataLinksEditor.vue'
const props=defineProps<{definition:FlowDefinition;schema:ModelSchema;kind:'rules'|'dataLinks';disabled?:boolean}>(),emit=defineEmits<{apply:[FlowFormLogic]}>()
const editing=ref<FlowFormLogic>({rules:[],dataLinks:[]}),busy=ref(false),error=ref(''),source=ref(''),confirmed=ref(false)
const sources=ref<{id:string;name:string;logic:FlowFormLogic}[]>([])
const clone=<T,>(v:T):T=>JSON.parse(JSON.stringify(v))
const logic=(p?:FormPresentation):FlowFormLogic=>clone({rules:p?.rules||[],dataLinks:p?.dataLinks||[]})
let generation=0
async function initialize(){
 const token=++generation;busy.value=true
 editing.value=clone(props.definition.formLogic||logic(props.schema.presentation));confirmed.value=!!props.definition.formLogic;source.value='';error.value='';busy.value=true
 sources.value=[{id:'base',name:'绑定模型的基础表单',logic:logic(props.schema.presentation)}]
 try{
  const nodes=[props.definition.application,...props.definition.nodes,props.definition.archive].filter(n=>!!n)
  const results=await Promise.all(nodes.map(async n=>{
   const binding=n!.formView;if(!binding||binding.mode==='INHERIT')return undefined
   const presentation=binding.mode==='TEMPLATE'?(await api<{definition:FormPresentation}>('/admin/form-views/'+binding.id+'/versions/'+binding.version)).definition:binding.config
   return {id:n!.id,name:n!.name+' · 原节点配置',logic:logic(presentation)}
  }))
  if(token!==generation)return
  sources.value.push(...results.filter((s):s is NonNullable<typeof s>=>!!s))
  if(!props.definition.formLogic&&sources.value.every(s=>JSON.stringify(s.logic)===JSON.stringify(editing.value)))confirmed.value=true
 }catch(e){if(token===generation)error.value='原配置读取失败，请关闭后重试：'+(e as Error).message}finally{if(token===generation)busy.value=false}
}
onMounted(initialize)
onBeforeUnmount(()=>{generation++})
// Live edits are part of the workflow draft, so switching sections never loses them.
watch(editing,()=>{if(!busy.value&&!props.disabled&&!error.value&&confirmed.value&&JSON.stringify(editing.value)!==JSON.stringify(props.definition.formLogic))emit('apply',clone(editing.value))},{deep:true,flush:'sync'})
watch(()=>props.definition.formLogic,value=>{if(!value){initialize();return}if(JSON.stringify(value)!==JSON.stringify(editing.value))editing.value=clone(value)},{deep:true})
async function importSource(){const item=sources.value.find(s=>s.id===source.value);if(!item)return;try{await ElMessageBox.confirm('用“'+item.name+'”替换编辑区的联动规则？应用后所有节点使用这一份规则；原发布和原模板内容保留。','导入流程联动',{confirmButtonText:'导入',cancelButtonText:'取消'})}catch{return}confirmed.value=true;editing.value=clone(item.logic)}
function apply(){if(busy.value||props.disabled||error.value||!confirmed.value)return;emit('apply',clone(editing.value))}
</script>
<template>
 <section class="flow-logic-editor" :aria-busy="busy">
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <div class="flow-logic-import"><select v-model="source" aria-label="导入已有联动来源" :disabled="busy||disabled"><option value="">导入已有配置（可选）</option><option v-for="s in sources" :key="s.id" :value="s.id">{{s.name}} · {{s.logic.rules.length}} 条条件 / {{s.logic.dataLinks.length}} 条数据</option></select><el-button :disabled="busy||disabled||!source" @click="importSource">导入配置</el-button><span>修改后保存流程草稿</span></div>
  <el-alert v-if="!confirmed&&!busy" title="旧节点存在不同联动，请选择要沿用的配置，或确认当前规则。原发布和模板保留。" type="warning" :closable="false"/>
  <fieldset :disabled="busy||disabled" class="flow-logic-body">
   <FormRulesEditor v-show="kind==='rules'" v-model="editing.rules" :schema="schema"/>
   <DataLinksEditor v-show="kind==='dataLinks'" v-model="editing.dataLinks" :schema="schema"/>
  </fieldset>
  <div v-if="!confirmed&&!busy" class="flow-logic-confirm"><el-button :disabled="disabled||!!error" @click="confirmed=true;apply()">确认将当前规则用于所有节点</el-button></div>
 </section>
</template>
<style scoped>
.flow-logic-import{display:flex;align-items:center;gap:12px;margin:0 0 16px;flex-wrap:wrap}.flow-logic-import select{max-width:440px;flex:1;min-width:220px;border:1px solid var(--el-border-color);border-radius:6px;padding:8px 12px;background:var(--el-bg-color);color:var(--el-text-color-regular)}.flow-logic-import span{font-size:12px;color:var(--el-text-color-secondary);margin-left:auto}.flow-logic-body{border:0;margin:0;padding:0;min-height:280px;min-width:0}.flow-logic-confirm{margin-top:16px}
</style>
