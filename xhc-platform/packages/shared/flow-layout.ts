import {approverLabels,type FlowDefinition,type RouteStep} from './flow-api'
type GraphNode={id:string;name:string;kind?:string;notice?:string;state?:string;people?:{id:string;name:string}[];mode?:string;actual?:boolean}
type StructureStep={node:string}|{id:string;type:string;branches:{id:string;name:string;steps:StructureStep[]}[]}

/** Display projection only: routing remains the authoritative structured execution graph. */
export function projectFlowGraph(d:FlowDefinition){
 const nodes:GraphNode[]=[{id:'napplication',name:d.application?.name||'发起申请',kind:'APPLICATION'},...d.nodes.map(n=>({...n,notice:approverLabels[n.approver.type]})),{id:'narchive',name:d.archive?.name||'流程归档',kind:'ARCHIVE'}]
 return projectTopology(nodes,d.routing||d.nodes.map(n=>({node:n.id})))
}
function projectTopology(nodes:GraphNode[],routing:StructureStep[]){
 const edges:{id:string;from:string;to:string;name:string;branchId?:string;container:string;index:number}[]=[]
 function edge(from:string,to:string,name:string,branchId:string|undefined,container:string,index:number){edges.push({id:'route_'+from+'_'+to+(branchId?'_'+branchId:''),from,to,name,branchId,container,index})}
 function walk(steps:StructureStep[],from:string,end:string,firstName='流转',branchId?:string){let current=from,label=firstName,branch=branchId;const container=branchId||'';for(const [index,step] of steps.entries()){if('node'in step){edge(current,step.node,label,branch,container,index);current=step.node}else{nodes.push({id:step.id,name:step.type==='PARALLEL'?'并行分支':'条件分支',kind:step.type,notice:'条件与路径'});const join=step.id+'_join';nodes.push({id:join,name:step.type==='PARALLEL'?'等待全部分支':'分支汇合',kind:'JOIN',notice:'按配置汇合'});edge(current,step.id,label,branch,container,index);for(const b of step.branches)walk(b.steps,step.id,join,b.name,b.id);current=join}label='流转';branch=undefined}edge(current,end,label,branch,container,steps.length)}
 walk(routing,'napplication','narchive')
 return {nodes,edges}
}

/** Only project the server's authorized preview; never load the editable definition. */
export function projectRoutePreview(graph:any){
 if(graph.directed)return {nodes:graph.nodes as GraphNode[],edges:graph.connections as {id:string;from:string;to:string;name:string}[]}
 const nodes:GraphNode[]=[{...graph.application,id:'napplication',kind:'APPLICATION'}]
 function steps(items:any[]):StructureStep[]{return items.map(s=>{if(s.branches)return {id:s.id,type:s.kind,branches:s.branches.map((b:any)=>({id:b.id,name:b.name,steps:steps(b.steps)}))};nodes.push({...s});return {node:s.id}})}
 const routing=steps(graph.steps||[]);nodes.push({...graph.archive,id:'narchive',kind:'ARCHIVE'});return projectTopology(nodes,routing)
}

/** Remove obsolete visual points when a draft is saved after node/branch deletion. */
export function pruneFlowLayout(d:FlowDefinition){
 if(!d.layout)return
 const graph=projectFlowGraph(d),nodeIds=new Set(graph.nodes.map(n=>n.id)),edgeIds=new Set((d.connections||graph.edges).map(e=>e.id))
 d.layout={...(d.layout.anchors?{anchors:Object.fromEntries(Object.entries(d.layout.anchors).filter(([id])=>edgeIds.has(id)))}:{}),nodes:Object.fromEntries(Object.entries(d.layout.nodes).filter(([id])=>nodeIds.has(id))),edges:Object.fromEntries(Object.entries(d.layout.edges).filter(([id])=>edgeIds.has(id)))}
}
