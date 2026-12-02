<script setup lang="ts">
import {computed} from 'vue'
import {ElMessage} from 'element-plus'
import type {FlowDefinition} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import {connectionProblem,anchorLayout} from '../../../../packages/shared/flow-graph-edit'
import ConnectionConditionEditor from './ConnectionConditionEditor.vue'
const definition=defineModel<FlowDefinition>({required:true})
const props=defineProps<{id:string;schema:ModelSchema;disabled?:boolean}>(),emit=defineEmits<{close:[]}>()
const edge=computed(()=>definition.value.connections?.find(e=>e.id===props.id))
const nodes=computed(()=>[definition.value.application,...definition.value.nodes,definition.value.archive].filter(n=>!!n))
function endpoint(event:Event,side:'from'|'to'){
 const e=edge.value;if(!e||props.disabled)return
 const input=event.target as HTMLSelectElement,id=input.value,from=side==='from'?id:e.from,to=side==='to'?id:e.to
 const problem=connectionProblem(definition.value.connections!,from,to,e.id)
 if(problem){ElMessage.warning(problem);input.value=e[side];return}
 const next=JSON.parse(JSON.stringify(definition.value)) as FlowDefinition,target=next.connections!.find(x=>x.id===e.id)!
 target.from=from;target.to=to;const anchors={...next.layout?.anchors?.[e.id]};delete anchors[side];next.layout=anchorLayout(next.layout,e.id,anchors);definition.value=next
}
function remove(){if(props.disabled||!edge.value)return;definition.value={...definition.value,connections:definition.value.connections!.filter(e=>e.id!==props.id)};emit('close')}
</script>
<template><div v-if="edge" class="edge-config"><label>出口名称<input v-model="edge.name" :disabled="disabled" aria-label="连线名称" maxlength="100"></label><label>源节点<select :value="edge.from" :disabled="disabled" aria-label="连线起点" @change="endpoint($event,'from')"><option v-for="n in nodes.filter(n=>n.id!=='narchive')" :key="n.id" :value="n.id">{{n.name}}</option></select></label><label>目标节点<select :value="edge.to" :disabled="disabled" aria-label="连线终点" @change="endpoint($event,'to')"><option v-for="n in nodes.filter(n=>n.id!=='napplication')" :key="n.id" :value="n.id">{{n.name}}</option></select></label><h3>出口条件</h3><fieldset :disabled="disabled"><ConnectionConditionEditor v-model="edge.condition" :schema="schema"/></fieldset><p>按提交时的表单值判断。必须恰好命中一个出口；零个或多个出口符合时，阻止提交并提示找不到唯一的流转节点。无条件出口始终符合。</p><div class="exit-actions"><el-popconfirm title="删除这条出口连线？" @confirm="remove"><template #reference><el-button size="small" :disabled="disabled" type="danger" plain>删除连线</el-button></template></el-popconfirm><el-button size="small" @click="emit('close')">返回节点配置</el-button></div></div></template>
<style scoped>.edge-config{display:grid;gap:16px}.edge-config label{display:grid;gap:8px;color:var(--el-text-color-secondary,#8395af);font-size:11px}.edge-config input,.edge-config select{width:100%;min-width:0;box-sizing:border-box;padding:9px;border:1px solid var(--el-border-color,#dfe7f1);border-radius:5px;background:var(--el-bg-color,#fff);color:var(--el-text-color-regular,#526985)}.edge-config h3{margin:4px 0 0;font-size:12px}.edge-config fieldset{border:0!important;padding:0!important}.edge-config p{font-size:11px;line-height:1.9;color:var(--el-text-color-secondary,#8395af);margin:0}.exit-actions{display:flex;flex-wrap:wrap;gap:8px}</style>
