import {api} from './api'
import type {ModelSchema,RecordData} from './model-api'
import {evaluatePresentation} from './form-presentation'
export type FormEventName='LOAD'|'CHANGE'|'ROW_ADD'|'ROW_REMOVE'|'BEFORE_SAVE'|'AFTER_SAVE'|'BEFORE_SUBMIT'|'AFTER_SUBMIT'|'BEFORE_APPROVE'|'AFTER_APPROVE'|'BEFORE_RETURN'|'AFTER_RETURN'|'BEFORE_REJECT'|'AFTER_REJECT'|'BEFORE_RESUBMIT'|'AFTER_RESUBMIT'|'BUTTON'
export interface FormEventDetail {table?:string;rowIndex?:number;row?:RecordData;action?:string}
/** Local UI metadata only; never stored in business data. */
export interface RowMutation {kind:'ADD'|'REMOVE';index:number}
export function matchesEvent(binding:FormEventBinding,event:FormEventName,field=''){return binding.event===event&&(!binding.field||binding.field===field||field.startsWith(binding.field+'.'))}
export interface FormEventBinding {event:FormEventName;scriptId:string;version:number;field?:string}
export interface FormEventContext {modelId:string;modelVersion:number;recordId?:string;runId?:string;taskId?:string;workflowId?:string;workflowVersion?:number;workflowRevision?:number}
export interface ScriptCommand {type:string;field?:string;table?:string;index?:number;value?:unknown;message?:string}
export interface ScriptResult {ok:boolean;commands?:ScriptCommand[];error?:string;timeout?:boolean;durationMs:number}
export interface FormRuntimeHandle {dispatch:(event:FormEventName,field?:string)=>Promise<RecordData>;flush:()=>Promise<void>;prepare:(event:FormEventName)=>Promise<()=>Promise<RecordData>>}
export function runIsolated(code:string,data:RecordData,event:FormEventName='LOAD',field='',context:Record<string,unknown>={}):Promise<ScriptResult>{
 return new Promise((resolve,reject)=>{const worker=new Worker(new URL('./form-script.worker.ts',import.meta.url),{type:'module'});const timer=setTimeout(()=>{worker.terminate();resolve({ok:false,error:'脚本超过执行时限，已终止',timeout:true,durationMs:5000})},5000);worker.onmessage=e=>{clearTimeout(timer);worker.terminate();resolve(e.data)};worker.onerror=()=>{clearTimeout(timer);worker.terminate();reject(new Error('隔离脚本运行环境加载失败'))};try{worker.postMessage(JSON.parse(JSON.stringify({code,data,event,field,context})))}catch(e){clearTimeout(timer);worker.terminate();reject(e)}})
}
export interface IssuedScript {executionId:string;id:string;version:number;code:string}
export async function prepareFormEvent(context:FormEventContext,schema:ModelSchema,event:FormEventName,field=''){
 if(!(schema.presentation?.events||[]).some(b=>matchesEvent(b,event,field)))return [] as IssuedScript[]
 return api<IssuedScript[]>('/form-events/runtime',{method:'POST',body:JSON.stringify({...context,event,field})})
}
export async function executeFormEvent(context:FormEventContext,schema:ModelSchema,data:RecordData,event:FormEventName,field='',issued?:IssuedScript[],detail:FormEventDetail={}){
 const scripts=issued||await prepareFormEvent(context,schema,event,field),commands:ScriptCommand[]=[];let current=data
 for(const script of scripts){let result:ScriptResult;try{result=await runIsolated(script.code,current,event,field,{...context,...detail});if(result.ok){const next=applyScriptCommands(schema,current,result.commands||[],event);if(next.errors.length)throw new Error(next.errors.join('；'));current=next.data}}catch(e){result={ok:false,error:(e as Error).message,durationMs:0}}
  await api('/form-events/report',{method:'POST',body:JSON.stringify({id:script.executionId,outcome:result.ok?'SUCCESS':result.timeout?'TIMEOUT':'ERROR',durationMs:Math.min(result.durationMs,30000),commandCount:Math.min(result.commands?.length||0,100),fields:[...new Set((result.commands||[]).map(c=>c.table||c.field).filter((field):field is string=>!!field&&schema.fields.some(f=>f.key===field)))].slice(0,40)})})
  if(!result.ok)throw new Error('表单扩展 '+script.id+'：'+result.error);commands.push(...(result.commands||[]))
 }return commands
}
export function applyScriptCommands(schema:ModelSchema,data:RecordData,commands:ScriptCommand[],event:FormEventName){
 if(commands.length>2000)throw new Error('表单事件调用超出限额');const next=JSON.parse(JSON.stringify(data)) as RecordData,states:Record<string,{hidden?:boolean;readOnly?:boolean;required?:boolean}>={},messages:string[]=[],errors:string[]=[];const after=event.startsWith('AFTER_'),noWrite=after||['BEFORE_RETURN','BEFORE_REJECT','BEFORE_RESUBMIT'].includes(event)
 for(const c of commands){if(!c||typeof c.type!=='string')throw new Error('SDK 输出格式无效');if(['notify','log'].includes(c.type)){if(c.type==='notify')messages.push(String(c.message||'').slice(0,300));continue}const f=schema.fields.find(f=>f.key===(c.type==='rowSet'?c.table:c.field));if(!f)throw new Error('脚本引用了当前不可见字段');
  if(c.type==='error'){errors.push(String(c.message||'表单校验未通过').slice(0,300));continue}
  if(noWrite)throw new Error('此事件只能校验和提示，不能修改单据数据')
  const modes=evaluatePresentation(schema,next).modes,locked=f.readOnly||f.hidden||['READ','HIDDEN'].includes(modes[f.key]||'')
  if(c.type==='set'){if(locked||f.calculation)throw new Error('脚本不能修改只读字段：'+f.label);if(f.type==='subtable')throw new Error('明细字段请使用 setRowValue；增删行由表单控件处理');next[f.key]=c.value as RecordData[string]}
  else if(c.type==='rowSet'){const child=f.config?.fields?.find(x=>x.key===c.field),rows=next[f.key];if(locked||!child||child.readOnly||child.calculation||['READ','HIDDEN'].includes(modes[f.key+'['+c.index+'].'+c.field]||'')||!Array.isArray(rows)||!Number.isInteger(c.index)||c.index!<0||c.index!>=rows.length)throw new Error('脚本不能修改该明细字段');(rows[c.index!] as RecordData)[child.key]=c.value as RecordData[string]}
  else if(c.type==='visible')(states[f.key]||={}).hidden=!c.value
  else if(c.type==='readOnly'){(states[f.key]||={}).readOnly=!!c.value}
  else if(c.type==='required'){(states[f.key]||={}).required=!!c.value}
  else throw new Error('SDK 操作未登记')
 }return {data:next,states,messages,errors}
}
