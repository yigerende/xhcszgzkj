import type {FlowEdgeAnchors,FlowLayout} from './flow-api'
export interface ConnectedNodeRequest {from:string;kind:string;point:{x:number;y:number};anchors:FlowEdgeAnchors;positions:FlowLayout['nodes']}

export function connectionProblem(edges:{id:string;from:string;to:string}[],from:string,to:string,id?:string){
 if(from===to||from==='narchive'||to==='napplication')return '申请只能作为起点，归档只能作为终点，不能连接自身'
 if(!id&&edges.length>=240)return '最多配置 240 条连接线'
 const others=edges.filter(e=>e.id!==id),visited=new Set<string>()
 function reaches(at:string):boolean{if(at===from)return true;if(visited.has(at))return false;visited.add(at);return others.filter(e=>e.from===at).some(e=>reaches(e.to))}
 if(reaches(to))return '此连接会形成循环，请使用流程退回操作'
}
export function anchorLayout(layout:FlowLayout|undefined,id:string,anchors:FlowEdgeAnchors):FlowLayout{
 return {...layout,nodes:{...layout?.nodes},edges:{...layout?.edges},anchors:{...layout?.anchors,[id]:anchors}}
}
