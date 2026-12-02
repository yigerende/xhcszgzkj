import {api} from './api'
export type CrmField={key:string;label:string;type:string;required?:boolean;options?:string[];ref?:string;readOnly?:boolean;sensitive?:boolean}
export type CrmObject={key:string;name:string;states:string[];columns:string[];fields:CrmField[];customerRequired:boolean;actions:string[]}
export type CrmRecord={id:string;kind:string;name:string;code:string;status:string;version:number;data:Record<string,any>;customer_id:string|null;customer_name?:string;owner:string|null;owner_name?:string;owner_pending?:boolean;pool_id?:string;pool_name?:string;security_level:number;archived:boolean;updated_at:string;created_at:string;last_follow_at?:string;followup_state?:string;canEdit?:boolean;poolRestricted?:boolean;history?:any[];members?:any[];approvals?:any[]}
export const crmNames:Record<string,string>={overview:'销售工作台',customers:'客户管理',contacts:'联系人',leads:'线索管理',pool:'客户公海',opportunities:'商机管理',activities:'跟进与拜访',products:'产品与价格',quotes:'报价管理',samples:'样品与技术协同',contracts:'合同管理',orders:'销售订单',receivables:'回款计划',payments:'回款登记',invoices:'开票申请',service:'售后与客户成功',campaigns:'市场营销',partners:'渠道伙伴',registrations:'渠道商机报备',analytics:'销售分析'}
export const crmDescriptions:Record<string,string>={quotes:'统一产品明细与报价版本，价格和条款经审批后确认。',analytics:'基于当前数据权限汇总，金额按币种分别统计。'}
export function crmValue(value:any):string{if(value===null||value===undefined||value==='')return '—';if(Array.isArray(value))return value.map(x=>x.label||x.name||'明细').join('、')||'—';if(typeof value==='object')return value.label||'—';return String(value)}
export const crmPost=(path:string,body:unknown)=>api('/crm/'+path,{method:'POST',body:JSON.stringify(body)})
export const crmLocked=(r:CrmRecord)=>r.archived||['待审批','已通过','已确认','履行中','已完成','已交付','已结清','已开票','已登记','已作废','已取消','已转化'].includes(r.status)
