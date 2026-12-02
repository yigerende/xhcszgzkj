import type {ModelField} from './model-api'
import type {FormPresentation} from './form-presentation'

export const dividerStyles=[{id:'tab',name:'色块标题'},{id:'bar',name:'侧边强调'},{id:'line',name:'简洁横线'},{id:'band',name:'柔和色带'},{id:'center',name:'居中分隔'},{id:'dashed',name:'虚线分隔'}] as const
export const dividerTones=[{id:'blue',name:'冷蓝'},{id:'teal',name:'青绿'},{id:'violet',name:'紫色'},{id:'slate',name:'石墨'}] as const
export interface FormDivider {id:string;title:string;description?:string;style:typeof dividerStyles[number]['id'];tone:typeof dividerTones[number]['id'];before?:string}
export type FormLayoutField=ModelField & {divider?:FormDivider}
export const dividerKey=(id:string)=>'divider:'+id
export function newDivider():FormDivider{return {id:'d'+crypto.randomUUID().replaceAll('-',''),title:'分隔标题',description:'',style:'tab',tone:'blue'}}
export function dividerField(divider:FormDivider,columns:number):FormLayoutField{return {key:dividerKey(divider.id),label:divider.title,type:'section',width:columns,required:false,options:[],divider}}
/** Visual elements never enter the schema fields or the business record. */
export function formLayoutFields(fields:ModelField[],dividers:FormDivider[]=[],columns=2):FormLayoutField[]{
 const result:FormLayoutField[]=[]
 for(const field of fields){for(const d of dividers)if(d.before===field.key)result.push(dividerField(d,columns));result.push(field)}
 for(const d of dividers)if(!d.before)result.push(dividerField(d,columns))
 return result
}
export function orderedFormFields(fields:ModelField[],order:string[]=[]){const ranks=new Map(order.map((key,i)=>[key,i]));return [...fields].sort((a,b)=>(ranks.get(a.key)??1000)-(ranks.get(b.key)??1000))}
/** One atomic layout update preserves elements omitted by field visibility. */
export function layoutFromItems(items:FormLayoutField[],config:FormPresentation):FormPresentation{
 const order=items.filter(f=>!f.divider).map(f=>f.key),seen=new Set<string>()
 const dividers=items.flatMap((item,index)=>{if(!item.divider)return [];seen.add(item.divider.id);return [{...item.divider,before:items.slice(index+1).find(f=>!f.divider)?.key||''}]})
 return {...config,order:[...order,...(config.order||[]).filter(k=>!order.includes(k))],dividers:[...dividers,...(config.dividers||[]).filter(d=>!seen.has(d.id))]}
}
export function moveLayoutItem(items:FormLayoutField[],key:string,boundary:number){const from=items.findIndex(f=>f.key===key);if(from<0)return items;const next=[...items],item=next.splice(from,1)[0]!;next.splice(Math.max(0,boundary-(from<boundary?1:0)),0,item);return next}
