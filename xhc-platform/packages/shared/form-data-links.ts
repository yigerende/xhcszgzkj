import type {FormCondition} from './form-presentation'
export interface DataLink {
 id:string;name:string;trigger:string
 source:{type:'DIRECTORY'|'MODEL'|'BROWSER';modelId?:string;browserId?:string;version?:number;filters?:{field:string;op:string;value:string|number|boolean}[]}
 matches:{source:string;field:string}[];conditions:FormCondition[];match:'ALL'|'ANY'
 mappings:{source:string;target:string}[];empty:'CLEAR'|'KEEP'|'ERROR';multiple:'ERROR'|'FIRST'|'ALL'|'COUNT'
}
export const directoryLinkFields=[{key:'id',label:'人员账号 ID',type:'text'},{key:'name',label:'人员姓名',type:'text'},{key:'department',label:'所属部门（对象）',type:'department'},{key:'department_id',label:'部门 ID',type:'text'},{key:'department_name',label:'部门名称',type:'text'},{key:'position_names',label:'有效岗位名称（多个以顿号连接）',type:'text'}]
export function watchedLinkFields(link:DataLink){return [link.trigger,...link.matches.map(m=>m.field),...link.conditions.map(c=>c.field)]}
