import {makeNode,type FlowDefinition} from '../../../../packages/shared/flow-api'
import {anchorLayout,type ConnectedNodeRequest} from '../../../../packages/shared/flow-graph-edit'
import type {ModelSchema} from '../../../../packages/shared/model-api'

/** One new node and one outgoing edge; existing exits and their conditions are untouched. */
export function appendConnectedNode(definition:FlowDefinition,schema:ModelSchema,request:ConnectedNodeRequest){
 if(!definition.connections||request.from==='narchive'||!['APPROVAL','HANDLE','COPY'].includes(request.kind)||![definition.application,...definition.nodes].some(n=>n?.id===request.from))throw new Error('请选择有效的起始节点')
 if(definition.nodes.length>=60||definition.connections.length>=240)throw new Error('最多配置 60 个业务节点、240 条连线')
 const next=JSON.parse(JSON.stringify(definition)) as FlowDefinition,n=makeNode(schema,next.nodes.length),edge='e'+crypto.randomUUID().replaceAll('-','').slice(0,12)
 n.kind=request.kind as 'APPROVAL'|'HANDLE'|'COPY';n.name=request.kind==='COPY'?'抄送通知':request.kind==='HANDLE'?'业务办理':'新审批节点';n.approver={type:'UNASSIGNED',id:'',includeDescendants:false};next.nodes.push(n)
 next.connections!.push({id:edge,name:'新出口',from:request.from,to:n.id,condition:null})
 next.layout=anchorLayout(next.layout,edge,request.anchors);next.layout.nodes={...request.positions,...next.layout.nodes,[n.id]:request.point}
 return {next,id:n.id,edge}
}
