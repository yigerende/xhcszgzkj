import {formatDate} from './api'
import {crmValue, type CrmObject} from './crm-api'

const standard:Record<string,string> = {
  number:'编号', name:'名称', customer:'客户', owner:'负责人', status:'状态',
  last_follow_at:'最近跟进', followup_state:'跟进状态', updated_at:'更新时间'
}
export function ledgerFields(object?:CrmObject) {
  return [
    ...Object.entries(standard).map(([key,label]) => ({key,label,type:'system'})),
    ...(object?.fields || []).filter(f => !['files','items'].includes(f.type) && !(f.key in standard))
  ]
}
export function ledgerCell(row:any, key:string, type:string) {
  if (key === 'number') return row.number || row.code || '—'
  if (key === 'owner') return row.owner_name || '—'
  if (key === 'customer') return row.customer_name || '—'
  if (key === 'last_follow_at' || key === 'updated_at') return row[key] ? formatDate(row[key]).slice(0,10) : '—'
  if (key === 'followup_state') {
    const labels:Record<string,string>={unfollowed:'尚未跟进',overdue:'已逾期',due:'今日跟进',scheduled:'已安排',normal:'正常'}
    return labels[row[key]] || '—'
  }
  if (type === 'system') return crmValue(row[key])
  const v=row.data?.[key]
  if (v != null && v !== '' && ['money','computed','number'].includes(type) && Number.isFinite(Number(v))) {
    const currency=type==='money'||key==='amount' ? row.data?.currency : ''
    return Number(v).toLocaleString('zh-CN',{maximumFractionDigits:2})+(currency?' '+currency:'')
  }
  return crmValue(v)
}
