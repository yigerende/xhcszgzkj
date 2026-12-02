<script setup lang="ts">
import {computed,watch} from 'vue'
import {ElMessage} from 'element-plus'
import {connectionProblem,anchorLayout} from '../../../../packages/shared/flow-graph-edit'
import {makeNode,approverLabels,type FlowDefinition,type FlowEdgeAnchors} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import FlowConnectionGraph from '../../../../packages/shared/FlowConnectionGraph.vue'
import {reportLayoutActivity} from '../../../../packages/shared/activity'
import {appendConnectedNode} from './flow-connected-node'
import type {ConnectedNodeRequest} from '../../../../packages/shared/flow-graph-edit'
const definition=defineModel<FlowDefinition>({required:true}),props=defineProps<{schema:ModelSchema;selected:string;disabled?:boolean}>(),emit=defineEmits<{select:[id:string];configure:[id:string,section:string]}>()
const edgeId=defineModel<string>('edgeId',{default:''})
watch(()=>definition.value.connections,edges=>{if(!edges?.some(e=>e.id===edgeId.value))edgeId.value=''}, {deep:true})
const nodes=computed(()=>[...(definition.value.application?[{...definition.value.application,kind:'APPLICATION'}]:[]),...definition.value.nodes,...(definition.value.archive?[{...definition.value.archive,kind:'ARCHIVE'}]:[])].map(n=>({...n,notice:approverLabels[n.approver.type]})))
function add(kind='APPROVAL',point?:{x:number;y:number},insertEdgeId?:string){
 if(props.disabled||!['APPROVAL','HANDLE','COPY'].includes(kind))return
 if(definition.value.nodes.length>=60){ElMessage.warning('最多配置 60 个业务节点');return}
 if(insertEdgeId&&(definition.value.connections?.length||0)>=240){ElMessage.warning('最多配置 240 条连接线');return}
 const next=JSON.parse(JSON.stringify(definition.value)) as FlowDefinition,exit=next.connections?.find(e=>e.id===insertEdgeId)
 if(insertEdgeId&&!exit)return
 const n=makeNode(props.schema,next.nodes.length);n.kind=kind as 'APPROVAL'|'HANDLE'|'COPY';n.name=kind==='COPY'?'抄送通知':kind==='HANDLE'?'业务办理':'新审批节点';n.approver={type:'UNASSIGNED',id:'',includeDescendants:false};next.nodes.push(n)
 if(exit){
  // Keep the original condition on the incoming edge; the inserted node continues unconditionally.
  const target=exit.to,id='e'+crypto.randomUUID().replaceAll('-','').slice(0,12);exit.to=n.id
  next.connections!.push({id,name:'流转',from:n.id,to:target,condition:null})
  if(next.layout){delete next.layout.edges[exit.id];const anchors=next.layout.anchors?.[exit.id];if(anchors)delete anchors.to}
 }
 if(point)next.layout={...next.layout,nodes:{...next.layout?.nodes,[n.id]:point},edges:{...next.layout?.edges}}
 definition.value=next;edgeId.value='';emit('select',n.id);reportLayoutActivity('change')
}
function connection(from:string,to:string,anchors:FlowEdgeAnchors={},id?:string){
 if(props.disabled)return;const problem=connectionProblem(definition.value.connections!,from,to,id);if(problem){ElMessage.warning(problem);return}
 const next=JSON.parse(JSON.stringify(definition.value)) as FlowDefinition
 if(id){const e=next.connections!.find(e=>e.id===id);if(!e)return;e.from=from;e.to=to}else{id='e'+crypto.randomUUID().replaceAll('-','').slice(0,12);next.connections!.push({id,name:'新出口',from,to,condition:null})}
 next.layout=anchorLayout(next.layout,id,anchors);definition.value=next;edgeId.value=id;reportLayoutActivity('change')
}
function dropOnEdge(event:DragEvent,id:string){const kind=event.dataTransfer?.getData('text/plain').replace(/^type:/,'');if(kind)add(kind,undefined,id)}
function addConnected(request:ConnectedNodeRequest){if(props.disabled)return;try{const result=appendConnectedNode(definition.value,props.schema,request);definition.value=result.next;edgeId.value='';emit('select',result.id);reportLayoutActivity('change')}catch(e){ElMessage.warning((e as Error).message)}}
function reconnect(id:string,from:string,to:string,anchors:FlowEdgeAnchors){connection(from,to,anchors,id)}
function link(){connection(props.selected||'napplication','narchive')}
function remove(id=props.selected){
 if(props.disabled||definition.value.nodes.length<=1||!definition.value.nodes.some(n=>n.id===id))return
 const next=JSON.parse(JSON.stringify(definition.value)) as FlowDefinition
 next.connections=next.connections!.filter(e=>e.from!==id&&e.to!==id);next.nodes=next.nodes.filter(n=>n.id!==id)
 definition.value=next;edgeId.value='';emit('select','napplication');reportLayoutActivity('change')
}
function selectEdge(id:string){edgeId.value=id}
defineExpose({removeNode:remove,add})
</script>
<template><section class="connections-editor"><header><b>节点组件</b><span>{{nodes.length}} 个节点 · {{definition.connections?.length}} 条连线</span><button v-for="item in [{kind:'APPROVAL',name:'审批'},{kind:'HANDLE',name:'办理'},{kind:'COPY',name:'抄送'}]" :key="item.kind" :disabled="disabled||definition.nodes.length>=60" :draggable="!disabled&&definition.nodes.length<60" @dragstart="$event.dataTransfer?.setData('text/plain','type:'+item.kind)" @click="add(item.kind)">＋ {{item.name}}</button><button :disabled="disabled" @click="link">＋ 连线</button><button v-if="definition.nodes.some(n=>n.id===selected)" :disabled="disabled||definition.nodes.length<=1" @click="remove()">删除所选节点</button></header>
 <FlowConnectionGraph :nodes="nodes" :edges="definition.connections||[]" :selected="selected" :edge-id="edgeId" :layout="definition.layout" :editable="!disabled" reconnect @update:layout="definition.layout=$event" @add="add" @add-connected="addConnected" @connect="connection" @reconnect="reconnect" @select="edgeId='';emit('select',$event)" @edge="selectEdge">
  <template #edge-tools="{edge:exit}"><div @dragover.prevent @drop.prevent="dropOnEdge($event,exit.id)"><el-dropdown trigger="click" :disabled="disabled||definition.nodes.length>=60" @command="add($event,undefined,exit.id)"><button class="edge-add" type="button" :disabled="disabled||definition.nodes.length>=60" :aria-label="'在连线 '+exit.name+' 插入节点'">＋</button><template #dropdown><el-dropdown-menu><el-dropdown-item v-for="item in [{kind:'APPROVAL',name:'审批'},{kind:'HANDLE',name:'办理'},{kind:'COPY',name:'抄送'}]" :key="item.kind" :command="item.kind">插入{{item.name}}节点</el-dropdown-item></el-dropdown-menu></template></el-dropdown></div></template>
 </FlowConnectionGraph>
</section></template>
<style scoped>.edge-add{width:25px;height:25px;border:1px solid var(--el-border-color,#dce5f1);border-radius:50%;background:var(--el-bg-color,#fff);color:var(--el-color-primary,#6d8cbf);font-size:16px}.connections-editor{min-width:0}header{display:flex;align-items:center;flex-wrap:wrap;gap:12px;background:white;padding:16px 20px;border-bottom:1px solid #e2e9f3;font-size:12px}header span{font-size:10px;color:#94a4bd;margin-right:auto}button{color:#6383bd;font-size:11px;cursor:pointer}button:disabled{opacity:.4}.edge-config{margin:0;padding:20px;border:0;border-top:1px solid #e2e9f3;background:white;display:grid;grid-template-columns:1fr 1fr;gap:18px}.edge-config label{display:grid;gap:6px;font-size:11px;margin-bottom:10px;color:#7b8eaa}input,select{min-width:0;width:100%;box-sizing:border-box;padding:8px;border:1px solid #dfe7f1;border-radius:5px;background:white;color:#526985}.edge-config p{grid-column:1/-1;font-size:11px;line-height:1.8;color:#91a1b8}</style>
