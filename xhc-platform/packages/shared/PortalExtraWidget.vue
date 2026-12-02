<script setup lang="ts">
import PortalCrmLedger from './PortalCrmLedger.vue'
import {ledgerCell,ledgerFields} from './portal-crm-ledger'
import {usePortalPreview} from './portal-preview'
import {statusTone} from './portal-signals'
import PortalSectionTitle from './PortalSectionTitle.vue'
import {computed,watch} from 'vue'
import {useRouter,useRoute} from 'vue-router'
import {openMobileBusiness} from './mobile-list-state'
import {useAuth} from './auth'
import {approvalText} from './flow-api'
import {displayValue} from './model-api'
import {api,formatDate} from './api'
import type {PageResult} from './pagination'
import {readPortalRecordPage} from './portal-record-pages'
import {usePagedList} from './usePagedList'
import PageBar from './PageBar.vue'
import Icon from './Icon.vue'
import './collaboration.css'
const props=defineProps<{widget:any;desktop?:boolean;pcCompanion?:boolean;month?:string;desk?:boolean;crmDefinitions?:any[];mobile?:boolean;compact?:boolean;editorial?:boolean;overview?:boolean;portalId?:string;subject?:{organization:string;person:string;position:string}}>(),auth=useAuth(),router=useRouter(),route=useRoute()
const preview=usePortalPreview()
const kind=computed(()=>props.widget.type),source=computed(()=>props.widget.sourceId),recordView=computed(()=>props.widget.recordView||'')
const link=computed(()=>{const menus=auth.user?.menus||[];if(recordView.value)return menus.find(m=>m.pageKey==='model-view:'+source.value+':'+recordView.value)?.path||menus.find(m=>m.pageKey==='model:'+source.value)?.path||'';return menus.find(m=>m.pageKey===(kind.value==='records'?'model:':'crm-')+source.value)?.path||(kind.value==='records'?'/records':'')})
const table=computed(()=>props.desktop&&kind.value==='crmRecords'&&props.widget.appearance?.desktopPanel==='table')
const scoped=computed(()=>!!(props.subject?.organization||props.subject?.person||props.subject?.position)),supported=computed(()=>!scoped.value||!recordView.value&&!!((props.subject?.person||props.subject?.position)?props.widget.recordScope?.scopePersonField:props.widget.recordScope?.scopeDepartmentField||props.widget.recordScope?.scopePersonField))
const {result,rows,page,pageSize,total,busy,error,load}=usePagedList<any>(()=>!source.value||!supported.value?'':recordView.value&&props.portalId?'/portal/'+props.portalId+'/records/'+props.widget.id:scoped.value&&props.portalId?'/portal/'+props.portalId+'/subject-records/'+props.widget.id:kind.value==='records'?'/models/'+encodeURIComponent(source.value)+'/records':kind.value==='crmRecords'?'/crm/records/'+encodeURIComponent(source.value):'',():Record<string,string>=>scoped.value?{desktopTable:String(!!table.value),organization:props.subject?.organization||'',person:props.subject?.person||'',position:props.subject?.position||''}:kind.value==='crmRecords'?{q:props.widget.query||'',tab:props.widget.mode||'all',status:table.value?props.widget.appearance?.desktopStatus||'':''}:{q:props.widget.query||'',...(recordView.value&&props.widget.recordDisplay?.monthField&&props.month?{month:props.month}:{})},undefined,(url,signal)=>{
 const params=new URLSearchParams(url.split('?')[1])
 if(props.portalId&&!scoped.value&&(recordView.value||kind.value==='crmRecords')&&params.get('page')==='1'&&params.get('pageSize')==='10')
  return readPortalRecordPage(props.portalId,props.widget.id,props.month||'',!!props.desktop,signal)
 return api<PageResult<any>>(url,{signal})
})
const emit=defineEmits<{'record-count':[number|undefined]}>()
watch([total,busy,error,result,supported],()=>{if(props.overview)emit('record-count',supported.value&&result.value&&!error.value&&!busy.value?total.value:undefined)},{immediate:true})
const crmObject=computed(()=>props.crmDefinitions?.find(o=>o.key===source.value))
const isSummary=computed(()=>!table.value&&(props.desk||props.editorial||props.mobile&&props.compact)&&props.widget.showHeader!==false&&!!link.value)
const visibleRows=computed(()=>isSummary.value?rows.value.slice(0,Math.max(1,Math.min(10,Number(props.widget.appearance?.mobilePreviewLimit)||3))):rows.value)
const crmColumns=computed(()=>{
 const object=crmObject.value
 if(kind.value!=='crmRecords'||!object)return []
 return (object.columns as string[]).filter(k=>!['name','currency','status','customer'].includes(k)).map(k=>object.fields.find((f:any)=>f.key===k)).filter((f:any)=>f&&!['reference','files','items'].includes(f.type)&&rows.value.some((r:any)=>r.data?.[f.key]!=null&&r.data?.[f.key]!=='')).slice(0,3)
})
function columnValue(r:any,f:any){
 const v=r.data?.[f.key]
 return ['money','number'].includes(f.type)&&typeof v==='number'?v.toLocaleString('zh-CN',{maximumFractionDigits:2})+(f.type==='money'&&r.data?.currency?' '+r.data.currency:''):displayValue(v)||'—'
}
const summaries=computed(()=>kind.value==='crmRecords'?crmColumns.value:result.value?.summaryFields||[]),display=computed(()=>result.value?.display||{}),today=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Shanghai'}).format(new Date())
function state(r:any){return recordView.value?(r.data?.[display.value.statusField]||''):r.display_status||r.status||(r.approval_status?approvalText(r.approval_status):'台账记录')}
const bands=computed(()=>{
 const groups=new Map<string,any[]>()
 for(const row of rows.value){const label=String(state(row)||'未设置状态');if(!groups.has(label))groups.set(label,[]);groups.get(label)!.push(row)}
 return [...groups.entries()]
})
function coverage(row:any){
 const [need,available]=props.widget.recordDisplay?.fields||[]
 const allowed=(id:string)=>summaries.value.some((f:any)=>f.key===id&&['money','number'].includes(f.type))
 if(!allowed(need)||!allowed(available))return null
 const required=row.data?.[need],stock=row.data?.[available]
 if(required==null||stock==null||!Number.isFinite(Number(stock))||!(Number(required)>0))return null
 return Math.max(0,Math.round(Number(stock)/Number(required)*100))
}
const coverageRows=computed(()=>visibleRows.value.map(row=>({row,percent:coverage(row)})))
function completion(row:any):number|null{
 const value=row.data?.[display.value.progressField]
 return typeof value==='number'&&Number.isFinite(value)?value:null
}
function deadline(r:any){const d=r.data?.[display.value.dueField];if(typeof d!=='string'||!d)return '';const done=!!r.data?.[display.value.completedField]||(display.value.closedValues||[]).includes(r.data?.[display.value.statusField]);return !done&&d<today?'已延期 · '+d:'截止 '+d}
const links=computed(()=>props.widget.menuIds.map((id:string)=>auth.user?.menus.find(m=>m.id===id&&m.path)).filter(Boolean))
function open(r:any){if(!link.value)return;const target={path:link.value,query:{record:r.id,...(kind.value==='records'?{model:source.value}:{tab:props.widget.mode||'all'})}}
 preview({title:r.title||r.name,section:props.widget.title,fields:[
  {label:'编号',value:r.number||r.code},{label:'状态',value:state(r)},
  ...(table.value?ledgerFields(crmObject.value).filter(f=>(props.widget.appearance?.desktopColumns||crmObject.value?.columns||[]).includes(f.key)&&!['number','name','status','owner'].includes(f.key)).map(f=>({label:f.label,value:ledgerCell(r,f.key,f.type)})):summaries.value.map((f:any)=>({label:f.label,value:columnValue(r,f)}))),
  {label:'负责人',value:r.owner_name},{label:'截止日期',value:display.value.dueField?r.data?.[display.value.dueField]:undefined}
 ],open:()=>props.mobile?openMobileBusiness(router,route,target):router.push(target)})
}
const serviceCard=computed(()=>props.mobile&&props.desk&&props.widget.appearance?.recordLayout==='service')
function openService(){
 const target={path:link.value,query:kind.value==='crmRecords'?{tab:props.widget.mode||'all'}:{model:source.value}}
 preview({title:props.widget.title,section:props.widget.appearance?.deskGroup||props.widget.title,
  fields:[{label:'当前数量',value:String(total.value)},...visibleRows.value.map(r=>({label:r.code||r.number||'记录',value:r.name||r.title}))],
  action:'进入业务页面',open:()=>openMobileBusiness(router,route,target)})
}
</script>
<template><section v-if="pcCompanion" class="pc-project-list"><header><b>{{widget.title}}</b><router-link v-if="link" :to="link">查看全部</router-link></header><p v-if="busy||error||!supported||!rows.length">{{error||(!supported?'不适用当前范围':busy?'读取中':'暂无记录')}}</p><button v-for="r in busy?[]:rows.slice(0,3)" :key="r.id" :disabled="!link" @click="open(r)"><Icon class="pc-project-icon" :name="widget.appearance?.icon||'folder'"/><span>{{r.title||r.name}}</span><small>{{state(r)}}</small></button></section><button v-else-if="serviceCard" v-show="widget.appearance?.emptyState!=='hide'||total||busy||error" type="button" class="phone-service-card" :data-widget="widget.id" :data-role-service="widget.appearance?.mobileServiceGroup||undefined" :data-art="widget.appearance?.icon==='wallet'?'wallet':'folder'" :disabled="!link||busy||!!error||!supported" @click="openService">
 <Icon v-if="widget.appearance?.mobileServiceGroup" :name="widget.appearance?.icon||'folder'" class="role-service-art"/><b>{{widget.title}}</b><span>{{error?'读取失败':!supported?'当前范围不可用':busy?'读取中':total+' '+(widget.appearance?.caption||'条记录')}}</span><Icon name="chevronRight"/>
 </button><section v-else v-show="widget.appearance?.emptyState!=='hide'||busy||error||total>0||['apps','links','metrics','text'].includes(widget.type)" :data-emphasis="widget.appearance?.emphasis" :data-density="widget.appearance?.density" :data-widget="widget.id" :data-empty-state="widget.appearance?.emptyState||'compact'" :data-empty="!busy&&!error&&total===0" :data-kind="kind" class="pew cw" :class="{'pew-mobile':mobile,'pew-view':!!recordView}"><header v-if="widget.showHeader!==false"><PortalSectionTitle v-if="!compact&&(widget.appearance?.icon||widget.appearance?.caption)" :widget="widget"/><h2 v-else>{{widget.title}}<span v-if="isSummary&&!editorial&&!busy&&!error&&total>0" class="pwm-count">{{total}}</span></h2><router-link v-if="link&&['records','crmRecords'].includes(kind)" :to="{path:link,query:kind==='records'?{model:source}:{tab:widget.mode||'all'}}">查看全部 →</router-link></header><p v-if="error" class="cw-error">{{error}}</p><div v-if="kind==='text'" class="cw-article pew-content"><img v-if="widget.imageId" :src="'/api/portal/files/'+widget.imageId" :alt="widget.title" loading="lazy"><template v-for="(b,i) in widget.blocks" :key="i"><h2 v-if="b.type==='heading'">{{b.text}}</h2><blockquote v-else-if="b.type==='quote'">{{b.text}}</blockquote><ul v-else-if="b.type==='bullet'"><li>{{b.text}}</li></ul><p v-else>{{b.text}}</p></template><p v-if="!widget.imageId&&!widget.blocks?.length" class="cw-empty">暂无内容</p></div><div v-else-if="kind==='links'" class="pew-links"><router-link v-for="m in links" :key="m.id" :to="m.path"><Icon :name="m.icon||'grid'"/><span>{{m.name}}</span><b>↗</b></router-link><p v-if="!links.length" class="cw-empty">暂无授权链接</p></div><template v-else><PortalCrmLedger v-if="table&&supported&&!error" :widget="widget" :object="crmObject" :rows="rows" :busy="busy" :can-open="!!link" @open="open"/><div v-else-if="widget.recordDisplay?.progressField&&supported&&!error" class="monthly-progress">
 <button v-for="row in busy?[]:rows" :key="row.id" type="button" :disabled="!link" @click="open(row)">
  <span class="progress-title"><b>{{row.title||row.name}}</b><strong>{{completion(row)==null?'':completion(row)+'%'}}</strong></span>
  <progress v-if="completion(row)!=null" :value="completion(row)!" max="100" :aria-label="row.title+'完成率'"/>
  <span v-for="f in summaries.filter((f:any)=>f.key!==display.progressField&&row.data?.[f.key]!=null)" :key="f.key" class="progress-field">{{columnValue(row,f)}}</span>
 </button>
 <p v-if="busy||!rows.length" class="cw-empty">{{busy?'正在读取…':'本月暂无完成记录'}}</p>
 <PageBar v-if="total>pageSize" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/>
 </div><div v-else-if="desk&&widget.appearance?.recordLayout==='coverage'&&supported&&!error" :class="['desk-coverage',{'is-featured':widget.appearance?.emphasis==='primary'}]">
 <button v-for="{row,percent} in busy?[]:coverageRows" :key="row.id" :disabled="!link" @click="open(row)">
  <b>{{row.title||row.name}}</b><span class="desk-stock-track"><i :style="{width:Math.min(100,percent||0)+'%'}"/></span><strong>{{percent==null?'—':percent+'%'}}</strong>
  <span v-if="widget.appearance?.emphasis==='primary'" class="desk-goal-fields"><span v-for="f in summaries.slice(0,2)" :key="f.key">{{f.label}} <b>{{columnValue(row,f)}}</b></span></span>
 </button><div v-if="!busy&&!rows.length&&widget.appearance?.emphasis==='primary'" class="desk-goal-empty"><strong>— <small>%</small></strong><i class="desk-stock-track"/><span>当前范围暂无目标记录</span></div><p v-else-if="busy||!rows.length" class="cw-empty">{{busy?'正在读取…':'当前范围暂无记录'}}</p>
 </div><div v-else-if="desk&&widget.appearance?.recordLayout==='board'&&supported&&!error" class="desk-kanban">
 <div v-for="[label,items] in busy?[]:bands" :key="label" class="desk-lane"><h3><i/>{{label}}</h3>
 <button v-for="r in items.slice(0,widget.appearance?.mobilePreviewLimit||3)" :key="r.id" :disabled="!link" @click="open(r)"><b>{{r.title||r.name}}</b><small>{{deadline(r)||r.number||r.code}}</small></button></div>
 <p v-if="busy||!rows.length" class="cw-empty">{{busy?'正在读取…':'当前范围暂无记录'}}</p>
 </div><div v-else-if="overview&&!desk&&!mobile&&!error&&supported" class="po-table-scroll"><table class="po-record-table"><thead><tr><th v-if="kind==='crmRecords'">编号</th><th>名称</th><th v-if="kind==='crmRecords'&&!crmColumns.length">负责人</th><th v-for="f in summaries" :key="f.key">{{f.label}}</th><th v-if="recordView&&display.dueField">截止日期</th><th v-else-if="!recordView&&!crmColumns.length">更新时间</th><th>状态</th></tr></thead><tbody><tr v-for="r in busy?[]:visibleRows" :key="r.id"><td v-if="kind==='crmRecords'">{{r.number||r.code||'—'}}</td><td><button v-if="link" @click="open(r)">{{r.title||r.name}}</button><span v-else>{{r.title||r.name}}</span></td><td v-if="kind==='crmRecords'&&!crmColumns.length">{{r.owner_name||'—'}}</td><td v-for="f in summaries" :key="f.key">{{columnValue(r,f)}}</td><td v-if="recordView&&display.dueField" :class="{'pew-overdue':deadline(r).startsWith('已延期')}">{{r.data?.[display.dueField]||'—'}}</td><td v-else-if="!recordView&&!crmColumns.length">{{formatDate(r.updated_at||r.created_at)}}</td><td><span :data-status-tone="statusTone(state(r))">{{state(r)||'—'}}</span></td></tr><tr v-if="busy||!rows.length"><td colspan="24" class="pb-table-empty">{{busy?'正在读取…':display.overdueOnly?'暂无延期记录':'当前范围暂无记录'}}</td></tr></tbody></table></div><div v-else class="pew-list" :class="{'desk-agenda':desk&&widget.appearance?.recordLayout==='agenda'}" :aria-busy="busy"><button v-for="r in busy?[]:visibleRows" :key="r.id" @click="open(r)"><span class="pew-record-icon"><Icon :name="widget.appearance?.icon||'file'"/></span><div><b>{{r.title||r.name}}</b><span v-if="recordView&&summaries.length" class="pew-summary"><span v-for="f in summaries" :key="f.key"><em>{{f.label}}</em> {{columnValue(r,f)}}</span></span><small v-if="recordView&&deadline(r)" :class="{'pew-overdue':deadline(r).startsWith('已延期')}">{{deadline(r)}}</small><small v-else-if="!recordView">{{formatDate(r.updated_at||r.created_at)}}</small></div><span v-if="state(r)" class="cw-tag" :data-status-tone="overview?statusTone(state(r)):undefined">{{state(r)}}</span></button><p v-if="!error&&(busy||!rows.length)" class="cw-empty"><Icon v-if="compact&&!busy" class="pwm-empty-icon" name="file"/>{{busy?'正在读取…':!supported?'此明细未配置当前对象的业务归属':!source?'请先配置数据来源':display.overdueOnly?'暂无延期未完成事项':'暂无符合条件的授权记录'}}</p></div><PageBar v-if="!widget.recordDisplay?.progressField&&!isSummary&&total>(overview?pageSize:0)" v-model:page="page" v-model:page-size="pageSize" :total="total" :busy="busy" @change="load"/></template></section></template>
<style scoped>.pew-view .pew-list{min-height:115px}.pew-view .pew-list>button{padding:13px 0}.pew-summary{display:flex;gap:4px 14px;flex-wrap:wrap;color:#6f819b;font-size:11px;margin-top:7px;line-height:1.7}.pew-summary>span{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pew-summary em{font-style:normal;color:#93a0b4}.pew-list .pew-overdue{color:#bd7856}.pew-view .cw-empty{padding:24px 10px}.pew-view :deep(.page-bar){padding-top:10px;padding-bottom:12px}.pew-view>header{padding-top:16px;padding-bottom:12px}.pew{min-width:0;display:flex;flex-direction:column;overflow:hidden;border:1px solid var(--widget-border,#e3eaf4);background:var(--widget-background,#fff);border-radius:10px}.pew>header{display:flex;gap:12px;justify-content:space-between;align-items:center;padding:22px 24px 18px}.pew>header h2{font-size:15px;color:#304b6e;overflow-wrap:anywhere}.pew>header a{font-size:11px;white-space:nowrap;color:#8a9dbb}.pew-content{padding:0 24px 22px;overflow:auto}.pew-content>img{margin:12px auto;object-fit:contain}.pew-list{padding:0 24px;overflow:auto;max-height:400px}.pew-list>button{display:flex;align-items:center;gap:12px;border:0;border-bottom:1px solid #edf1f7;padding:16px 0;background:none;width:100%;text-align:left;color:#526f96}.pew-list>button>div{flex:1;min-width:0}.pew-list b{display:block;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}.pew-list small{display:block;color:#98a8bf;margin-top:8px;font-size:10px}.pew-record-icon{display:grid;place-items:center;background:#eff4fd;border-radius:7px;width:32px;height:35px;flex-shrink:0}.pew-record-icon svg{width:16px}.pew :deep(.page-bar){padding:14px 20px;margin-top:auto}.pew-links{padding:0 24px 18px;overflow:auto;max-height:390px}.pew-links a{display:flex;gap:12px;align-items:center;color:#526f96;text-decoration:none;padding:16px 0;border-bottom:1px solid #edf1f7;font-size:12px}.pew-links svg{width:18px;color:#8ca6d2}.pew-links b{margin-left:auto;color:#9bacc4}.pew-mobile>header{padding:19px 18px 14px}.pew-mobile .pew-content,.pew-mobile .pew-list{padding-left:18px;padding-right:18px}.pew:not(.pew-mobile) .pew-links{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:12px}.pew:not(.pew-mobile) .pew-links a{padding:16px 14px;border:1px solid #e8eef7;border-radius:8px;background:#f8fafd;transition:background .15s,border-color .15s}.pew:not(.pew-mobile) .pew-links a:hover{background:#edf3ff;border-color:#cbdaf6}.pew-links a:focus-visible{outline:2px solid #3266cd;outline-offset:2px}</style>

<style scoped>[data-empty="true"][data-empty-state="compact"]{height:auto!important;min-height:0!important}[data-empty="true"][data-empty-state="compact"] :deep(.cw-empty){min-height:0;padding:16px 20px;font-size:12px}[data-empty="true"][data-empty-state="compact"] :deep(.page-bar){display:none}</style>

<style scoped>
.monthly-progress{padding:0 14px 8px}.monthly-progress>button{display:grid;gap:6px;width:100%;min-width:0;padding:10px 0;text-align:start;border:0;background:none;font:inherit;color:var(--desk-ink,var(--text));cursor:pointer}
.monthly-progress>button+button{border-top:1px solid var(--desk-line,var(--line))}.progress-title{display:flex;gap:10px;align-items:baseline;justify-content:space-between}.progress-title b{font-size:14px}.progress-title strong{color:var(--desk-blue,var(--primary));font-variant-numeric:tabular-nums}
.monthly-progress progress{appearance:none;border:0;overflow:hidden;border-radius:8px;height:5px;width:100%;background:var(--desk-line,#e3eaf3)}.monthly-progress progress::-webkit-progress-bar{background:var(--desk-line,#e3eaf3)}.monthly-progress progress::-webkit-progress-value{background:#258983;border-radius:8px}.monthly-progress progress::-moz-progress-bar{background:#258983;border-radius:8px}.progress-field{font-size:12px;color:var(--desk-muted,var(--muted));overflow-wrap:anywhere}
</style>
