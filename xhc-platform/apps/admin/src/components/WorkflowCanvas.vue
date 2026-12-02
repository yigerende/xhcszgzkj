<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {makeNode,approverLabels,type FlowDefinition,type RouteStep,type RouteBranch,type FlowEdgeAnchors} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import FlowConnectionGraph from '../../../../packages/shared/FlowConnectionGraph.vue'
import {connectionProblem,anchorLayout} from '../../../../packages/shared/flow-graph-edit'
import {appendConnectedNode} from './flow-connected-node'
import type {ConnectedNodeRequest} from '../../../../packages/shared/flow-graph-edit'
import {projectFlowGraph} from '../../../../packages/shared/flow-layout'
import FlowConnectionsEditor from './FlowConnectionsEditor.vue'
import FlowAdvancedSettings from './FlowAdvancedSettings.vue'
import FlowExitTable from './FlowExitTable.vue'
import Icon from '../../../../packages/shared/Icon.vue'
import {reportLayoutActivity} from '../../../../packages/shared/activity'
const definition=defineModel<FlowDefinition>({required:true}),props=defineProps<{schema:ModelSchema;selected:string;branchId?:string;disabled?:boolean}>(),emit=defineEmits<{select:[id:string];branch:[id:string];view:[name:string];configure:[id:string,section:string]}>()
const view=ref('canvas'),dragged=ref(''),selectedEdge=ref(''),selectedGroup=ref(''),moveTarget=ref('')
watch(view,value=>emit('view',value))
const connectionId=defineModel<string>('edgeId',{default:''})
const connectionsEditor=ref<InstanceType<typeof FlowConnectionsEditor>>()
const projection=computed(()=>projectFlowGraph(definition.value))
const canConnect=computed(()=>definition.value.routing?.every(s=>'node'in s)&&definition.value.nodes.every(n=>!n.condition))
async function converted(){
 if(props.disabled||!canConnect.value)return
 const original=JSON.stringify(definition.value)
 try{await ElMessageBox.confirm('将当前串行步骤转换为自由连线。节点表单、操作人和前后动作保持；转换后自动保存并在当前流程版本生效。','启用自由连线',{confirmButtonText:'转换',cancelButtonText:'取消'})}catch{return}
 if(props.disabled||JSON.stringify(definition.value)!==original)return
 const next=JSON.parse(original) as FlowDefinition,ids=new Map(projection.value.edges.map((e,i)=>[e.id,'econverted_'+i]))
 next.connections=projection.value.edges.map(e=>({id:ids.get(e.id)!,name:e.name,from:e.from,to:e.to,condition:null}));delete next.routing
 const layout=next.layout;next.layout={nodes:layout?.nodes||{},edges:Object.fromEntries(Object.entries(layout?.edges||{}).filter(([id])=>ids.has(id)).map(([id,p])=>[ids.get(id)!,p])),...(layout?.anchors?{anchors:Object.fromEntries(Object.entries(layout.anchors).filter(([id])=>ids.has(id)).map(([id,p])=>[ids.get(id)!,p]))}:{})}
 return {next,ids}
}
async function enableConnections(){const result=await converted();if(result)definition.value=result.next}
async function reconnect(id:string,from:string,to:string,anchors:FlowEdgeAnchors){
 if(props.disabled)return;const edge=projection.value.edges.find(e=>e.id===id);if(!edge)return
 if(edge.from===from&&edge.to===to){definition.value.layout=anchorLayout(definition.value.layout,id,anchors);return}
 if(!canConnect.value){ElMessage.info('可拖动到当前节点的任意边缘；请点击分支或连线调整路径，以保留条件与并行汇合。');return}
 const problem=connectionProblem(projection.value.edges,from,to,id);if(problem){ElMessage.warning(problem);return}
 const result=await converted();if(!result)return;const targetId=result.ids.get(id)!,target=result.next.connections!.find(e=>e.id===targetId)!;target.from=from;target.to=to;result.next.layout=anchorLayout(result.next.layout,targetId,anchors);definition.value=result.next
}
async function connect(from:string,to:string,anchors:FlowEdgeAnchors){
 if(props.disabled||!canConnect.value)return;const problem=connectionProblem(projection.value.edges,from,to);if(problem){ElMessage.warning(problem);return}
 const result=await converted();if(!result)return;const id='e'+crypto.randomUUID().replaceAll('-','').slice(0,12);result.next.connections!.push({id,name:'新出口',from,to,condition:null});result.next.layout=anchorLayout(result.next.layout,id,anchors);definition.value=result.next
}
async function addConnected(request:ConnectedNodeRequest){if(props.disabled||!canConnect.value)return;const result=await converted();if(!result)return;try{const added=appendConnectedNode(result.next,props.schema,request);definition.value=added.next;emit('select',added.id);reportLayoutActivity('change')}catch(e){ElMessage.warning((e as Error).message)}}
function selectGraph(id:string){selectedEdge.value='';selectedGroup.value='';if(id.startsWith('g')){selectedGroup.value=id.replace(/_join$/,'');const step=group(id.replace(/_join$/,''));if(step)emit('branch',step.step.branches[0]!.id)}else emit('select',id)}
function selectEdge(id:string){selectedGroup.value='';selectedEdge.value=id;const branch=projection.value.edges.find(e=>e.id===id)?.branchId;if(branch)emit('branch',branch)}
const types=[{type:'APPLICATION',label:'申请',icon:'file'},{type:'APPROVAL',label:'审批',icon:'users'},{type:'ARCHIVE',label:'归档',icon:'briefcase'},{type:'COPY',label:'抄送',icon:'file'},{type:'HANDLE',label:'办理',icon:'form'},{type:'CONDITION',label:'条件分支',icon:'flow'},{type:'PARALLEL',label:'并行分支',icon:'layers'}]
function dropFree(kind:string,point:{x:number;y:number}){if(props.disabled)return;if(kind==='APPLICATION'||kind==='ARCHIVE'){emit('select',kind==='APPLICATION'?'napplication':'narchive');return}const length=routes().length;insert('',length,kind);const step=routes()[length];if(step){const id='node'in step?step.node:step.id;definition.value.layout={...definition.value.layout,nodes:{...definition.value.layout?.nodes,[id]:point},edges:{...definition.value.layout?.edges}}}}
function routes(){return definition.value.routing||[]}
function findBranch(id:string,steps=routes()):RouteBranch|undefined{for(const step of steps)if('branches'in step)for(const b of step.branches){if(b.id===id)return b;const nested=findBranch(id,b.steps);if(nested)return nested}}
function list(container:string){return container?findBranch(container)?.steps:routes()}
function findNode(id:string,steps=routes()):{steps:RouteStep[];index:number}|undefined{for(let i=0;i<steps.length;i++){const step=steps[i]!;if('node'in step&&step.node===id)return {steps,index:i};if('branches'in step)for(const b of step.branches){const found=findNode(id,b.steps);if(found)return found}}}
function ordered(steps=routes()):string[]{return steps.flatMap(s=>'node'in s?[s.node]:s.branches.flatMap(b=>ordered(b.steps)))}
function reorder(){const nodes=new Map(definition.value.nodes.map(n=>[n.id,n]));definition.value.nodes=ordered().map(id=>nodes.get(id)!)}
function branch(type:string,index:number,fallback=false):RouteBranch{return {id:'b'+crypto.randomUUID().replaceAll('-','').slice(0,12),name:fallback?'其他情况':type==='PARALLEL'?'并行路径 '+(index+1):'条件分支 '+(index+1),default:fallback,match:'ALL',conditions:fallback||type==='PARALLEL'?[]:[{field:props.schema.fields.find(f=>['number','money'].includes(f.type))?.key||props.schema.titleField,op:'NOT_EMPTY'}],steps:[]}}
function insert(container:string,index:number,kind:string){
 if(props.disabled)return
 if(definition.value.connections){if(kind==='APPLICATION'||kind==='ARCHIVE')emit('select',kind==='APPLICATION'?'napplication':'narchive');else connectionsEditor.value?.add(kind);return}
 if(kind==='APPLICATION'||kind==='ARCHIVE'){if(container||index!==(kind==='APPLICATION'?0:routes().length)){ElMessage.info('申请固定在流程起点，归档固定在全部路径结束后。');return}emit('select',kind==='APPLICATION'?'napplication':'narchive');return}
 const target=list(container);if(!target)return;let selectedNode=''
 if(kind==='CONDITION'||kind==='PARALLEL'){const g:RouteStep={id:'g'+crypto.randomUUID().replaceAll('-','').slice(0,12),type:kind,branches:[branch(kind,0),branch(kind,1,kind==='CONDITION')]};target.splice(index,0,g);emit('branch',g.branches[0]!.id)}
 else{if(definition.value.nodes.length>=60){ElMessage.warning('最多配置 60 个业务节点');return}const node=makeNode(props.schema,definition.value.nodes.length);node.kind=kind as 'APPROVAL'|'HANDLE'|'COPY';node.name=kind==='COPY'?'抄送通知':kind==='HANDLE'?'业务办理':'审批节点';definition.value.nodes.push(node);target.splice(index,0,{node:node.id});selectedNode=node.id}
 reorder();if(selectedNode)emit('select',selectedNode);reportLayoutActivity('change')
}
function dragPalette(e:DragEvent,kind:string){if(props.disabled){e.preventDefault();return}dragged.value='type:'+kind;e.dataTransfer?.setData('text/plain',dragged.value);if(e.dataTransfer)e.dataTransfer.effectAllowed='copy'}
function drop(container:string,index:number){const id=dragged.value;dragged.value='';if(props.disabled||!id)return;if(id.startsWith('type:'))return insert(container,index,id.slice(5));const source=findNode(id),target=list(container);if(!source||!target)return;const [item]=source.steps.splice(source.index,1);target.splice(index-(target===source.steps&&source.index<index?1:0),0,item!);reorder();emit('select',id);reportLayoutActivity('change')}
function group(id:string,steps=routes()):{steps:RouteStep[];index:number;step:Extract<RouteStep,{branches:RouteBranch[]}>}|undefined{for(let i=0;i<steps.length;i++){const step=steps[i]!;if('branches'in step){if(step.id===id)return {steps,index:i,step};for(const b of step.branches){const found=group(id,b.steps);if(found)return found}}}}
function addBranch(id:string){if(props.disabled)return;const g=group(id);if(!g||g.step.branches.length>=8)return;const i=g.step.type==='CONDITION'?g.step.branches.length-1:g.step.branches.length;const b=branch(g.step.type,i);g.step.branches.splice(i,0,b);emit('branch',b.id)}
function removeGroup(id:string){if(props.disabled)return;const g=group(id);if(!g)return;g.steps.splice(g.index,1,...g.step.branches.flatMap(b=>b.steps));reorder();ElMessage.info('已取消分支，内部节点按顺序保留为串行。');selectedGroup.value='';emit('select',definition.value.nodes[0]?.id||'napplication')}
function removeNode(id:string){if(props.disabled)return;if(definition.value.connections){connectionsEditor.value?.removeNode(id);return}if(definition.value.nodes.length<=1)return;const f=findNode(id);if(!f)return;f.steps.splice(f.index,1);definition.value.nodes=definition.value.nodes.filter(n=>n.id!==id);reorder();emit('select',definition.value.nodes[0]!.id)}
function moveNode(id:string,delta:number){if(props.disabled||definition.value.connections)return;const f=findNode(id);if(!f||f.index+delta<0||f.index+delta>=f.steps.length)return;const [item]=f.steps.splice(f.index,1);f.steps.splice(f.index+delta,0,item!);reorder()}
function branchGroup(id:string,steps=routes()):Extract<RouteStep,{branches:RouteBranch[]}>|undefined{for(const step of steps)if('branches'in step){if(step.branches.some(b=>b.id===id))return step;for(const b of step.branches){const found=branchGroup(id,b.steps);if(found)return found}}}
function moveBranch(id:string,delta:number){if(props.disabled)return;const g=branchGroup(id);if(!g)return;const i=g.branches.findIndex(b=>b.id===id),to=i+delta;if(to<0||to>=g.branches.length||g.branches[i]!.default||g.branches[to]!.default)return;g.branches.splice(to,0,g.branches.splice(i,1)[0]!);reorder();reportLayoutActivity('change')}
function removeBranch(id:string){if(props.disabled)return;const g=branchGroup(id),b=findBranch(id);if(!g||!b)return;if(g.branches.length<=2||b.default){ElMessage.info('每个分支组至少保留两条路径，并保留其他情况出口。');return}if(b.steps.length){ElMessage.info('请先将该分支内的节点拖到其他路径，再删除空分支。');return}g.branches=g.branches.filter(x=>x.id!==id);emit('branch',g.branches[0]!.id);reportLayoutActivity('change')}
const activeGroup=computed(()=>selectedGroup.value?group(selectedGroup.value)?.step:undefined)
const activeEdge=computed(()=>projection.value.edges.find(e=>e.id===selectedEdge.value))
const insertTypes=types.filter(t=>!['APPLICATION','ARCHIVE'].includes(t.type))
function insertAtEdge(id:string,kind:string){const e=projection.value.edges.find(e=>e.id===id);if(e)insert(e.container,e.index,kind);selectedEdge.value=''}
function dropAtEdge(event:DragEvent,id:string){const kind=event.dataTransfer?.getData('text/plain').replace(/^type:/,'');if(kind&&insertTypes.some(t=>t.type===kind))insertAtEdge(id,kind)}
function moveToEdge(){const e=activeEdge.value;if(!e||!moveTarget.value||props.disabled)return;dragged.value=moveTarget.value;drop(e.container,e.index);moveTarget.value='';selectedEdge.value=''}
defineExpose({removeNode,moveNode,insert,findBranch,moveBranch,removeBranch})
const rows=computed(()=>[definition.value.application!,...definition.value.nodes,definition.value.archive!].filter(Boolean))
function typeName(id:string,kind?:string){return id==='napplication'?'申请':id==='narchive'?'归档':kind==='COPY_ACK'?'抄送需提交':kind==='COPY'?'抄送':kind==='HANDLE'?'办理':'审批'}
</script>
<template><section class="workflow-canvas-studio"><div class="workflow-canvas-toolbar"><div><button type="button" :class="{active:view==='canvas'}" @click="view='canvas'">流程编排</button><button type="button" :class="{active:view==='nodes'}" @click="view='nodes'">节点信息</button><button type="button" :class="{active:view==='exits'}" @click="view='exits'">出口信息</button><button type="button" :class="{active:view==='advanced'}" @click="view='advanced'">高级设置</button></div><span>{{definition.nodes.length}} 个业务节点 · 拖动节点布局，连接线决定流转</span></div>
 <FlowConnectionsEditor v-if="definition.connections" v-show="view==='canvas'" ref="connectionsEditor" v-model="definition" v-model:edge-id="connectionId" :schema="schema" :selected="selected" :disabled="disabled" @select="emit('select',$event)" @configure="(id,section)=>emit('configure',id,section)"/>
 <div v-else-if="view==='canvas'" class="free-flow"><div class="free-palette"><button v-for="t in types" :key="t.type" :disabled="disabled" :draggable="!disabled" @dragstart="dragPalette($event,t.type)" @dragend="dragged=''" @click="insert('',routes().length,t.type)"><Icon :name="t.icon"/>{{t.label}}</button><button v-if="canConnect" :disabled="disabled" @click="enableConnections">启用自由连线</button></div>
  <div v-if="activeGroup" class="canvas-context"><b>{{activeGroup.type==='PARALLEL'?'并行分支':'条件分支'}}</b><button v-for="b in activeGroup.branches" :key="b.id" :class="{active:branchId===b.id}" @click="emit('branch',b.id)">{{b.name}}</button><button :disabled="disabled||activeGroup.branches.length>=8" @click="addBranch(activeGroup.id)">＋ 增加路径</button><el-popconfirm title="取消分支组后，内部节点按顺序保留为串行。" @confirm="removeGroup(activeGroup!.id)"><template #reference><button :disabled="disabled">取消分支组</button></template></el-popconfirm></div>
  <div v-else-if="activeEdge" class="canvas-context"><b>{{activeEdge.name}}</b><span>在此连线插入节点，或调整已有节点所在步骤</span><select v-model="moveTarget" :disabled="disabled" aria-label="移动已有节点"><option value="">选择要移到这里的节点</option><option v-for="n in definition.nodes" :key="n.id" :value="n.id">{{n.name}}</option></select><button :disabled="disabled||!moveTarget" @click="moveToEdge">移到此处</button></div>
  <FlowConnectionGraph :nodes="projection.nodes" :edges="projection.edges" :selected="selectedGroup||selected" :edge-id="selectedEdge" :layout="definition.layout" :editable="!disabled" :reconnect="canConnect" @add-connected="addConnected" @connect="connect" @reconnect="reconnect" @update:layout="definition.layout=$event" @select="selectGraph" @edge="selectEdge" @add="dropFree">
   <template #edge-tools="{edge}"><div @dragover.prevent @drop.prevent="dropAtEdge($event,edge.id)"><el-dropdown trigger="click" :disabled="disabled" @command="insertAtEdge(edge.id,$event)"><button type="button" class="edge-add" :disabled="disabled" :aria-label="'在连线 '+edge.name+' 插入节点'">＋</button><template #dropdown><el-dropdown-menu><el-dropdown-item v-for="t in insertTypes" :key="t.type" :command="t.type">{{t.label}}</el-dropdown-item></el-dropdown-menu></template></el-dropdown></div></template>
  </FlowConnectionGraph>
 </div>
 <fieldset v-if="view==='advanced'" :disabled="disabled" class="advanced-fieldset"><FlowAdvancedSettings v-model="definition" :schema="schema" :disabled="disabled"/></fieldset>
 <FlowExitTable v-if="view==='exits'" v-model="definition" :selected="definition.connections?connectionId:selectedEdge" :disabled="disabled" @select="definition.connections?connectionId=$event:selectEdge($event)"/>
 <div v-if="view==='nodes'" class="workflow-node-table"><table><thead><tr><th>节点名称</th><th>类型</th><th>操作人</th><th>表单模板</th><th>节点前</th><th>节点后</th><th>签字意见</th><th>配置</th></tr></thead><tbody><tr v-for="n in rows" :key="n.id" :class="{selected:selected===n.id}"><td>{{n.name}}</td><td>{{typeName(n.id,n.kind)}}</td><td><button type="button" :disabled="disabled" @click="emit('configure',n.id,'approver')">{{n.approverPolicy?.groups?n.approverPolicy.groups.length+' 个操作组':n.id==='napplication'&&!n.approverPolicy&&n.approver.type==='APPLICANT'?'所有人':approverLabels[n.approver.type]}}<small>{{n.approver.id}}</small></button></td><td><button type="button" :disabled="disabled" @click="emit('configure',n.id,'formView')">{{n.formView?.mode==='CUSTOM'?'独立表单':n.formView?.mode==='TEMPLATE'?'公共模板 V'+n.formView.version:'继承基础表单'}}</button></td><td><button type="button" :disabled="disabled" @click="emit('configure',n.id,'before')">{{n.hooks?.before?.length||0}} 个接口 / 动作<small>{{n.assignments?.before?.length||0}} 项字段赋值</small></button></td><td><button type="button" :disabled="disabled" @click="emit('configure',n.id,'after')">{{n.hooks?.after?.length||0}} 个接口 / 动作<small>{{n.assignments?.after?.length||0}} 项字段赋值</small></button></td><td><button type="button" :disabled="disabled" @click="emit('configure',n.id,'opinion')">设置意见</button></td><td><button type="button" @click="emit('select',n.id)">配置节点</button></td></tr></tbody></table><p>节点前在进入节点时执行；节点后在该节点完成后执行。接口通过已发布的业务动作挂载。</p></div>
</section></template>
<style scoped>
.advanced-fieldset{margin:0;padding:0;border:0;min-width:0}

.edge-add{width:25px;height:25px;border:1px solid var(--el-border-color,#dce5f1);border-radius:50%;background:var(--el-bg-color,#fff);color:var(--el-color-primary,#6d8cbf);font-size:16px;cursor:pointer}.canvas-context{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:12px 16px;background:var(--el-bg-color,#fff);border-top:1px solid var(--el-border-color-light,#e3ebf5);font-size:11px;color:var(--el-text-color-secondary,#8398b3)}.canvas-context button{color:var(--el-color-primary,#6288c0);cursor:pointer}.canvas-context button.active{font-weight:600;text-decoration:underline}.canvas-context select{padding:6px;border:1px solid var(--el-border-color,#dce5f1);border-radius:5px;background:var(--el-bg-color,#fff);color:inherit}.canvas-context button:disabled,.edge-add:disabled{opacity:.4;cursor:default}

.free-palette{display:flex;gap:8px;flex-wrap:wrap;padding:12px 16px;background:var(--el-bg-color,#fff);align-items:center}.free-palette button{display:flex;align-items:center;gap:5px;padding:7px 10px;border:1px solid var(--el-border-color,#dbe4ee);border-radius:5px;color:var(--el-text-color-regular,#547198);font-size:11px;cursor:pointer}.free-palette svg{width:13px;height:13px}.free-palette span{font-size:10px;color:var(--el-text-color-secondary)}

.workflow-canvas-studio{display:flex;flex-direction:column;min-width:0;background:#f5f8fd}.workflow-canvas-toolbar{display:flex;justify-content:space-between;align-items:center;gap:15px;background:#fff;border-bottom:1px solid #e4ebf4;padding:0 20px;min-height:58px}.workflow-canvas-toolbar>div{display:flex;gap:25px}.workflow-canvas-toolbar button{border-bottom:2px solid transparent;padding:19px 0;font-size:12px;color:#8ca1bd;cursor:pointer}.workflow-canvas-toolbar button.active{color:#5279bd;border-color:#6e8fd3}.workflow-canvas-toolbar>span{font-size:10px;color:#98acc6}.workflow-node-table{padding:20px;overflow:auto;min-height:650px;background:white}.workflow-node-table table{border-collapse:collapse;width:100%;min-width:760px;font-size:11px;color:#5c789d}.workflow-node-table th{text-align:left;font-weight:500;background:#f4f8fd;color:#8b9fba;padding:14px 12px}.workflow-node-table td{border-bottom:1px solid #e7edf6;padding:18px 12px;white-space:nowrap}.workflow-node-table small{display:block;color:#a3b1c4;margin-top:5px}.workflow-node-table button{color:#6287c4;cursor:pointer}.workflow-node-table tr.selected{background:#f3f7ff}.workflow-node-table p{font-size:11px;color:#8da3be;line-height:1.8;margin-top:20px}@media(max-width:1200px){.workflow-canvas-toolbar>span{display:none}}
</style>
