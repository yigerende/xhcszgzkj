// Shared legend for status text, distribution charts and aged balances.
export const agingBands = [
 {label:'未到期',color:'#8b9eb3'}, {label:'逾期1–30天',color:'#e7bd75'},
 {label:'逾期31–60天',color:'#dc8b50'}, {label:'逾期60天以上',color:'#af4551'},
 {label:'未填日期',color:'#b4b8bf'}
]
export function statusTone(value:unknown){
 const label=String(value||'')
 if(/未通过|未合格|不合格|测试失败|逾期|延期|风险|异常|退回|驳回|需返工|缺口|已终止/.test(label))return 'danger'
 if(/样品验证|样品测试|样品评估|试产|打样/.test(label))return 'trial'
 if(/商务洽谈|商务谈判|待审批|待确认|待复核|待评|待验收|催交|待上架|待备料|待交付|未到货|部分回款/.test(label))return 'warning'
 if(/已量产|合作中|赢单|已完成|已通过|已交付|已登记|已确认|已发布|已结|合格|入库完成/.test(label))return 'success'
 if(/需求确认|方案评估|报价中|已报价|进行中|处理中|跟进|部分交付|验证|报名中/.test(label))return 'active'
 return 'neutral'
}
export const statusColors={danger:'#b74d54',warning:'#b47a32',success:'#358477',active:'#3a719c',neutral:'#91a2b2',trial:'#8055cb'}
export const categoryColors=['#6286a9','#3e968e','#d7a05c','#798ca4','#89a79b','#b87c6c']

// The operations suite pairs readable labels with the same ink in charts, badges and icons.
export const operationsStatusColors = {danger:'#dc4355',warning:'#cb730c',success:'#008e79',active:'#2863ed',trial:'#8051ce',neutral:'#718198'}
export const operationsPalette = ['#3975f4','#0d9d8c','#8657db','#e8a239','#159db9','#ed707e']
export const operationsRanks = ['#3975f4','#548bff','#73a2fb','#94b5f9','#acc7e9']
export function metricIcon(label:string,fallback?:string){
 if(fallback&&fallback!=='chart')return fallback
 const icons:[RegExp,string][]=[
  [/逾期|超期|延期/,'clock'],[/利润|毛利/,'chart'],[/销售额|营收|收入|业绩/,'trendUp'],
  [/客户|人员|员工|人效/,'users'],[/商机|目标/,'target'],[/回款|应收|资金|金额/,'creditCard'],
  [/库存|物料/,'boxes'],[/订单|合同/,'contract'],[/绩效|评分/,'award'],[/任务|项目/,'clipboardCheck']
 ]
 return icons.find(([pattern])=>pattern.test(label))?.[1]||fallback||'chart'
}
