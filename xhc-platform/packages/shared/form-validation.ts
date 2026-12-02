import type {ModelField,RecordData} from './model-api'
export type FormIssue={path:string;label:string;message:string;removed?:boolean}
export function requiredIssues(fields:ModelField[],data:RecordData,prefix='',labelPrefix='',removed:string[]=[],modes:Record<string,string>={}):FormIssue[]{
 const issues:FormIssue[]=[]
 for(const f of fields){
  if(f.hidden||f.type==='section'||modes[prefix+f.key]==='HIDDEN')continue
  const value=data[f.key],path=prefix+f.key,label=labelPrefix+f.label
  if((f.required||modes[path]==='REQUIRED')&&(value==null||typeof value==='string'&&!value.trim()||Array.isArray(value)&&!value.length))issues.push({path,label,message:f.readOnly||removed.includes(f.key)?'必填值尚未带出，请联系管理员检查配置':'请完善此项',removed:removed.includes(f.key)})
  if(f.type==='subtable'&&Array.isArray(value))value.forEach((row,i)=>issues.push(...requiredIssues(f.config?.fields||[],row as RecordData,path+'['+i+'].',label+' · 第 '+(i+1)+' 行 · ',[],modes)))
 }
 return issues
}
