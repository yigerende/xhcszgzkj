<script setup lang="ts">
import {headlineMetrics} from './portal-desktop'
import {usePortalPreview} from './portal-preview'
import {softPortalIcons} from './theme/portal-icon-style'
import MarketingMetricIcon from './MarketingMetricIcon.vue'
import PortalRanking from './PortalRanking.vue'
import {calendarWindow,shanghaiToday} from './portal-period'
import PortalPanoramaPanel from './PortalPanoramaPanel.vue'
import PortalTrendCursor from './PortalTrendCursor.vue'
import PortalCompareTrend from './PortalCompareTrend.vue'
import {systemThemeSuite} from './system-theme'
import {agingBands,categoryColors,statusColors,statusTone,operationsStatusColors,operationsPalette,operationsRanks,metricIcon} from './portal-signals'
import PortalMetricSpark from './PortalMetricSpark.vue'
import PortalMetricOverview from './PortalMetricOverview.vue'
import PortalMobileMetrics from './PortalMobileMetrics.vue'
import PortalSectionTitle from './PortalSectionTitle.vue'
import {ref,computed,watch,onBeforeUnmount,inject,defineAsyncComponent} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {api,formatDate} from './api'
import {useAuth} from './auth'
import Icon from './Icon.vue'
import PageBar from './PageBar.vue'
const RegionMap=defineAsyncComponent(()=>import('./PortalRegionMap.vue'))
const props=defineProps<{widget:any;marketing?:boolean;desktop?:boolean;period?:string;panorama?:boolean;readings?:Record<string,any>;desk?:boolean;deskSparks?:Record<string,string>;portalId:string;from:string;to:string;mobile?:boolean;compact?:boolean;overview?:boolean;headline?:boolean;headlineOffset?:number;dynamic?:boolean;refreshToken?:number;subject?:{organization:string;person:string;position:string}}>(),auth=useAuth()
const route=useRoute(),router=useRouter()
const softIcons=inject(softPortalIcons,null)
const emit=defineEmits<{'desk-trend':[widgetId:string,series:Record<string,string>];'headline-values':[widgetId:string,values:Record<string,any>]}>()
const result=ref<any>(),busy=ref(false),error=ref(''),page=ref(1),pageSize=ref(10)
const trendMode=ref<'amount'|'ratio'>('amount')
const variant=computed(()=>props.panorama&&props.widget.appearance?.desktopTrends?trendMode.value:'')
const activeAnalysis=computed(()=>variant.value?props.widget.appearance.desktopTrends[variant.value]:props.widget.analysis)
const metrics=computed<any[]>(()=>result.value?.metrics||activeAnalysis.value.metrics.map((m:any)=>({...m,value:null,status:'LOADING'})))
const first=computed(()=>metrics.value[0]),points=computed<any[]>(()=>first.value?.points?.items||[]),type=computed(()=>props.widget.type)
const color=computed(()=>props.widget.analysis.accent||'#3563e9'),hasData=computed(()=>points.value.some(p=>p.value!==null))
const states:Record<string,string>={CONNECTED:'已连接',PARTIAL:'部分字段缺失',EMPTY:'暂无记录',PENDING:'待接入',DENIED:'数据权限受限',INVALID:'请重新绑定',LOADING:'读取中',UNATTRIBUTED:'暂不能分摊',UNAVAILABLE:'暂不可计算'}
const connected=computed(()=>metrics.value.filter(m=>['CONNECTED','PARTIAL','EMPTY'].includes(m.status)).length)
function snapshotText(m:any){if(m.snapshotMode==='batch')return m.snapshotDate?'最新整批快照 '+m.snapshotDate+'（截至 '+props.to+'）':'截至 '+props.to+' 暂无整批快照';return m.snapshotMode==='latest'?'截至 '+(m.snapshotAsOf||props.to)+' · 每组最新快照':'当前快照，不应用期间筛选'}
// Labels and display icons may differ between a trend and its headline.
function metricSignature(definition:Record<string,unknown>){
 const displayKeys=['label','icon','description']
 return JSON.stringify(Object.keys(definition).filter(key=>!displayKeys.includes(key)).sort().map(key=>[key,definition[key]]))
}
function sparkline(items:any[]){
 if(items.length<2||items.some(p=>p.value==null||!Number.isFinite(Number(p.value))))return ''
 const amounts=items.map(p=>Number(p.value)),low=Math.min(...amounts),high=Math.max(...amounts)
 return amounts.map((v,i)=>[(i*70/(amounts.length-1)).toFixed(1),high===low?13:(24-22*(v-low)/(high-low)).toFixed(1)].join(',')).join(' ')
}
watch(result,r=>{
 if(!props.desk||props.widget.type!=='trend')return
 const lines:Record<string,string>={}
 for(const def of props.widget.analysis.metrics){
  const observed=r?.metrics?.find((m:any)=>m.id===def.id)
  const line=sparkline(observed?.points?.items||[])
  if(line)lines[metricSignature(def)]=line
 }
 emit('desk-trend',props.widget.id,lines)
})
const headlineSparks=computed(()=>Object.fromEntries(props.desk&&props.headline?props.widget.analysis.metrics.map((def:any)=>[def.id,props.deskSparks?.[metricSignature(def)]]):[]))
function number(v:any,precision=2){return v===null||v===undefined?'—':Number(v).toLocaleString('zh-CN',{maximumFractionDigits:precision})}
function value(m:any){const n=Number(m.value);if(m.value===null||m.value===undefined)return {text:'—',unit:m.unit};if(Math.abs(n)>=100000000&&m.unit==='元')return {text:number(n/100000000,2),unit:'亿元'};if(Math.abs(n)>=10000&&m.unit==='元')return {text:number(n/10000,2),unit:'万元'};return {text:number(n,m.precision),unit:m.unit}}
function change(m:any){return m.value!=null&&m.previous!=null&&Number(m.previous)!==0?(Number(m.value)-Number(m.previous))/Math.abs(Number(m.previous))*100:null}
function comparison(m:any){
 const v=comparisonPeriod.value?m.history?.at(-1):m.monthValue,prior=m.previous
 const change=v!=null&&prior!=null&&Number(prior)!==0?(Number(v)-Number(prior))/Math.abs(Number(prior))*100:null
 const reason=m.status==='LOADING'?'读取中':m.status==='PENDING'?'待接入':m.status==='DENIED'?'权限受限':prior===0?priorLabel.value+'基数为零':m.timeMode==='snapshot'&&prior==null?'缺少'+priorLabel.value+'快照':'缺少可比数据'
 return {text:change==null?'—':(change>0?'↑ ':change<0?'↓ ':'')+number(Math.abs(change),1)+'%',tone:change==null||change===0?'flat':comparisonPeriod.value?(change>0?'positive':'negative'):(change>0)===(m.direction!=='lower')?'good':'bad',reason:change==null?reason:''}
}
const comparisonNote=computed(()=>{
 if(comparisonPeriod.value){
  const previous=result.value?.comparisonWindows?.at(-2)
  return previous?props.from+' 至 '+props.to+' 对比 '+previous.from+' 至 '+previous.to:''
 }
 const end=new Date(props.to+'T00:00:00Z')
 const limit=new Date(Date.UTC(end.getUTCFullYear(),end.getUTCMonth()+1,0)).getUTCDate()
 const prior=new Date(Date.UTC(end.getUTCFullYear(),end.getUTCMonth(),0))
 if(end.getUTCDate()!==limit)prior.setUTCDate(Math.min(end.getUTCDate(),prior.getUTCDate()))
 return props.to.slice(0,7)+'-01 至 '+props.to+' 对比 '+prior.toISOString().slice(0,7)+'-01 至 '+prior.toISOString().slice(0,10)
})
function path(m:any){if(!['crm','model'].includes(m.sourceType)||!['CONNECTED','PARTIAL','EMPTY'].includes(m.status))return undefined;return router.resolve({path:route.path,query:{...route.query,metricWidget:props.widget.id,metricVariant:variant.value||undefined,metricId:m.id,metricFrom:queryFrom.value,metricTo:props.to,metricOrg:props.subject?.organization||'',metricPerson:props.subject?.person||'',metricPosition:props.subject?.position||''}}).fullPath}
const previewMetric=usePortalPreview()
function openMetric(e:MouseEvent,m:any){
 if(!props.headline&&!props.desk)return
 e.preventDefault()
 const to=path(m)
 previewMetric({title:m.label,section:props.widget.title,fields:[
  {label:'本期',value:m.value==null?(states[m.status]||'暂无数据'):value(m).text+' '+(value(m).unit||'')},{label:'数据状态',value:states[m.status]},
  {label:'统计期间',value:m.timeMode==='snapshot'?snapshotText(m):queryFrom.value+' 至 '+props.to},
  ...(comparesPeriods.value?[{label:'较'+priorLabel.value,value:comparison(m).text+' '+comparison(m).reason},{label:'比较期间',value:comparisonNote.value+(m.timeMode==='snapshot'?'（取两个截止日的快照）':'')}]:[]),
  {label:'口径',value:m.formulaNote||m.description}
 ],action:to?'查看来源明细':'关闭',open:()=>to&&router.push(to)})
}
function percent(m:any){return m.value!=null&&Number(m.target)>0?Number(m.value)/Number(m.target)*100:null}
function warning(m:any){if(m.value==null)return 'unknown';if(m.warning==null)return 'unset';return (m.direction==='lower'?Number(m.value)>Number(m.warning):Number(m.value)<Number(m.warning))?'warn':'ok'}
const max=computed(()=>Math.max(0,...points.value.map(p=>Number(p.value)||0))),min=computed(()=>Math.min(0,...points.value.map(p=>Number(p.value)||0)))
const extent=computed(()=>max.value-min.value||1),barMax=computed(()=>Math.max(1,...points.value.map(p=>Math.abs(Number(p.value)||0))))
function x(i:number){return 64+(points.value.length<=1?270:i*540/(points.value.length-1))}
function y(v:number){return 186-(v-min.value)/extent.value*150}
const line=computed(()=>points.value.map((p,i)=>p.value==null?'':`${x(i)},${y(Number(p.value))}`).filter(Boolean).join(' '))
const area=computed(()=>points.value.length&&line.value?`${x(0)},${y(0)} ${line.value} ${x(points.value.length-1)},${y(0)}`:'')
const cursorSamples=computed(()=>points.value.flatMap((p,i)=>p.value==null?[]:[{
 label:String(p.label),x:x(i),values:[{y:y(Number(p.value)),color:color.value,text:number(p.value,first.value.precision)+' '+first.value.unit}]
}]))
const headlineColors=['var(--op-blue)','var(--op-green)','var(--op-cyan)','var(--op-violet)','var(--op-red)','var(--op-gold)']
const operations=computed(()=>systemThemeSuite.value==='operations')
const marketColors=['#2463ec','#36b990','#9e7ae8','#f6aa36','#7eb8ef','#65b4ba']
const palette=computed(()=>props.marketing?marketColors:operations.value?operationsPalette:[color.value,...categoryColors])
const comparing=computed(()=>type.value==='trend'&&(!!variant.value||activeAnalysis.value.metrics.length>1))
function barColor(label:string,i:number){
 if(props.marketing)return marketColors[i%marketColors.length]
 if(operations.value&&type.value==='ranking')return operationsRanks[Math.min(i,operationsRanks.length-1)]
 const tone=statusTone(label)
 return tone==='neutral'?palette.value[i%palette.value.length]:(operations.value?operationsStatusColors:statusColors)[tone]
}
const bands=computed(()=>{
 if(!props.widget.analysis.dimension.startsWith('@age.'))return points.value.map((p,i)=>({...p,color:barColor(p.label,i)}))
 return agingBands.filter(b=>b.label!=='未填日期'||points.value.some(p=>p.label===b.label)).map(b=>{
  const p=points.value.find(p=>p.label===b.label)
  return {...b,color:operations.value?(['#407bf5','#32b5a7','#f3b44c','#ed7180','#9aa7b9'][agingBands.indexOf(b)]||b.color):b.color,value:p?.value??(['CONNECTED','EMPTY'].includes(first.value?.status)?0:null)}
 })
})
const ringRequested=computed(()=>type.value==='composition'&&['donut','pie'].includes(props.widget.analysis.chart))
const ringSum=computed(()=>points.value.reduce((n,p)=>n+(Number(p.value)||0),0))
const ringValid=computed(()=>hasData.value&&ringSum.value>0&&points.value.every(p=>p.value!==null&&Number(p.value)>=0))
const selectedSegmentIndex=ref<number>()
watch([points,()=>props.dynamic],()=>{selectedSegmentIndex.value=undefined})
function toggleSegment(index:number){
 selectedSegmentIndex.value=selectedSegmentIndex.value===index?undefined:index
}
const ringSegments=computed(()=>{let offset=0;return points.value.map((p,i)=>{const portion=ringSum.value>0?Number(p.value)/ringSum.value:0;const v={...p,portion,offset,color:palette.value[i%palette.value.length]};offset+=portion;return v})})
const agingArcs=computed(()=>{
 let offset=0
 return bands.value.filter(b=>Number(b.value)>0&&ringSum.value>0).map(b=>{
  const size=Number(b.value)/ringSum.value*100
  const arc={...b,size,offset}
  offset+=size
  return arc
 })
})
const selectedSegment=computed(()=>selectedSegmentIndex.value===undefined?undefined:ringSegments.value[selectedSegmentIndex.value])
const stageRows=computed(()=>{const readable=['CONNECTED','EMPTY'].includes(first.value?.status),known=(props.widget.analysis.stageOrder||[]).map((label:string)=>{const found=points.value.find(p=>p.id===label);return {label,value:found?.value??(readable?0:null)}}),other=points.value.find(p=>p.id==='__other');return other?[...known,{label:'其他',value:other.value}]:known})
const previousMonth=computed(()=>!!props.marketing&&!!props.headline)
const comparisonPeriod=computed(()=>props.panorama&&props.headline?(props.period==='calendarMonth'?'month':props.period||'month'):'')
const comparisonLabels:Record<string,string>={week:'上周',month:'上月',quarter:'上季',year:'上年'}
const priorLabel=computed(()=>comparisonLabels[comparisonPeriod.value]||'上月')
const comparesPeriods=computed(()=>!!comparisonPeriod.value||previousMonth.value)
const monthlyTrend=computed(()=>props.panorama&&props.period==='month'&&type.value==='trend')
const ranking=computed(()=>props.panorama&&props.widget.appearance?.desktopPanel==='ranking')
const rankPeriod=ref<'week'|'month'|'year'>('week')
const marketingDays=ref<7|30|90>(30)
const queryFrom=computed(()=>{
 if(props.marketing&&type.value==='trend'){
  const start=new Date(props.to+'T00:00:00Z');start.setUTCDate(start.getUTCDate()-marketingDays.value+1);return start.toISOString().slice(0,10)
 }
 if(ranking.value)return calendarWindow(rankPeriod.value,props.to,0,props.to).from
 if(!monthlyTrend.value)return props.from
 const d=new Date(props.from.slice(0,7)+'-01T00:00:00Z');d.setUTCMonth(d.getUTCMonth()-5)
 return d.toISOString().slice(0,10)
})
function inspectRank(index:number){
 const row=points.value[index],metric=first.value
 const to=path(metric)
 previewMetric({title:row.label,section:props.widget.title,fields:[
  {label:'排名',value:String((page.value-1)*pageSize.value+index+1)},
  {label:metric.label,value:number(row.value,metric.precision)+' '+metric.unit},
  {label:'所属部门',value:row.department},{label:'单据数',value:row.records},{label:'统计期间',value:queryFrom.value+' 至 '+props.to}
 ],action:to?'查看本期全部来源单据':'关闭',open:()=>to&&router.push(to)})
}
const formatted=computed(()=>Object.fromEntries(metrics.value.map(m=>[m.id,value(m)])))
watch([result,()=>props.panorama,()=>props.headline],()=>{
 if(!props.panorama||!props.headline)return
 const readings=headlineMetrics(metrics.value,props.widget,true).map(m=>[m.id,{...value(m),value:m.value,label:m.label}])
 emit('headline-values',props.widget.id,Object.fromEntries(readings))
},{immediate:true})
const gradientId=computed(()=>'analysis-'+props.widget.id)
let sequence=0,controller:AbortController|undefined
async function load(){if(!props.portalId||props.portalId==='builtin')return;const n=++sequence;controller?.abort();controller=new AbortController();busy.value=true;error.value='';result.value=undefined;try{const r=await api('/portal/'+encodeURIComponent(props.portalId)+'/analytics/'+encodeURIComponent(props.widget.id)+'?'+new URLSearchParams({variant:variant.value,from:queryFrom.value,previousMonth:String(!!previousMonth.value),comparisonPeriod:comparisonPeriod.value,to:props.to,page:String(page.value),pageSize:String(comparing.value?100:pageSize.value),organization:props.subject?.organization||'',person:props.subject?.person||'',position:props.subject?.position||''}),{signal:controller.signal});if(n===sequence)result.value=r}catch(e){if(n===sequence&&!controller.signal.aborted)error.value=(e as Error).message}finally{if(n===sequence)busy.value=false}}
watch(()=>[props.portalId,props.widget,variant.value,monthlyTrend.value,comparisonPeriod.value,queryFrom.value,rankPeriod.value,props.from,props.to,props.refreshToken,props.subject?.organization,props.subject?.person,props.subject?.position],()=>{page.value=1;void load()},{immediate:true})
onBeforeUnmount(()=>{sequence++;controller?.abort()})
</script>
<template><div v-if="headline&&desk&&mobile&&widget.analysis.kpiLayout==='briefing'&&!error" class="briefing-values">
 <button v-for="m in metrics.slice(0,widget.appearance?.headlineCount||8)" :key="m.id" type="button" @click="openMetric($event,m)">
  <span>{{m.label}}</span>
  <strong :class="{'briefing-state':m.value==null}">{{m.value==null?(states[m.status]||'暂无数据'):value(m).text}}<small v-if="m.value!=null">{{value(m).unit}}</small></strong>
  <svg v-if="headlineSparks[m.id]" viewBox="-1 0 72 26" aria-hidden="true"><polyline :points="headlineSparks[m.id]" fill="none" stroke="currentColor" stroke-width="2"/></svg>
 </button>
 </div><div v-else-if="headline&&!error" class="pb-metric-group" :data-widget="widget.id">
 <details v-for="(m,metricIndex) in headlineMetrics(metrics,widget,desktop)" :key="m.id" class="pb-metric" :class="{'pc-kpi':desktop}" :style="operations?{'--signal':headlineColors[((headlineOffset||0)+metricIndex)%headlineColors.length]}:undefined">
  <summary @click="openMetric($event,m)"><span class="pb-metric-label"><MarketingMetricIcon v-if="marketing" :index="metricIndex"/><Icon v-else :name="(softIcons&&m.icon)||(operations||(desk&&mobile)?metricIcon(m.label,widget.appearance?.icon):widget.appearance?.icon||(m.unit==='元'?'wallet':m.unit==='人'?'users':'chart'))" class="pb-metric-icon"/><span v-if="desktop" class="pc-metric-name">{{m.label}}</span><template v-else>{{m.label}}</template></span><strong v-if="mobile&&desk&&m.value==null" class="desk-metric-state">{{states[m.status]||'暂无数据'}}</strong><strong v-else :key="dynamic?value(m).text:undefined" :class="{'portal-reading':m.value!=null}">{{value(m).text}}<small v-if="m.value!=null">{{value(m).unit}}</small></strong><PortalMetricSpark v-if="comparisonPeriod" :values="m.history" :label="m.label+'近八期趋势'"/><svg v-else-if="headlineSparks[m.id]" class="desk-mini-series" viewBox="-1 0 72 26" aria-hidden="true"><polyline :points="headlineSparks[m.id]" fill="none" stroke="currentColor" stroke-width="2"/></svg><em v-if="comparesPeriods" :title="comparisonNote+' '+comparison(m).reason">较{{priorLabel}} <span :data-comparison="comparison(m).tone">{{comparison(m).text}}</span><span v-if="m.status==='PENDING'"> · 待接入</span></em><em v-else-if="m.status==='CONNECTED'&&m.timeMode!=='snapshot'&&change(m)!==null" :data-comparison="change(m)===0?'flat':(change(m)!>0)===(m.direction!=='lower')?'good':'bad'">同比 {{change(m)!>0?'↑':change(m)!<0?'↓':''}}{{number(Math.abs(change(m)!),1)}}%</em><em v-else>{{m.status==='CONNECTED'?(m.timeMode==='snapshot'?'当前快照':'期间汇总'):states[m.status]}}</em></summary>
  <div class="pb-metric-pop"><b>{{widget.title}}</b><div v-for="item in metrics" :key="item.id"><span>{{item.label}}</span><strong>{{value(item).text}} {{value(item).unit}}</strong><small>{{states[item.status]}} · {{item.formulaNote||item.description}}</small><router-link v-if="path(item)" :to="path(item)!">来源台账 →</router-link></div></div>
 </details></div><section v-else :data-emphasis="widget.appearance?.emphasis" :data-widget="widget.id" class="pa" :class="[type,{mobile,'pa-kpi-rows':type==='kpi'&&widget.analysis.kpiLayout==='rows','pa-overview':type==='kpi'&&widget.analysis.kpiLayout==='overview','pa-stage-chart':widget.analysis.chart==='stages'}]" :style="{'--pa-accent':color}" :aria-busy="busy">
 <header v-if="widget.showHeader!==false"><div><span v-if="!widget.appearance?.icon" class="pa-mark"/><PortalSectionTitle v-if="!compact&&(widget.appearance?.icon||widget.appearance?.caption)" :widget="widget"/><h2 v-else><Icon v-if="panorama&&widget.appearance?.icon&&['alerts','progress'].includes(widget.appearance.desktopPanel)" class="pc-panel-symbol" :name="widget.appearance.icon"/>{{widget.title}}</h2></div><div v-if="variant" class="px-trend-switch"><button type="button" :aria-pressed="trendMode==='amount'" @click="trendMode='amount'">金额</button><button type="button" :aria-pressed="trendMode==='ratio'" @click="trendMode='ratio'">比率</button></div><button v-if="panorama" class="pc-metric-info" type="button" :popovertarget="gradientId+'-info'" :aria-label="widget.title+'指标口径'" title="指标口径"><Icon name="info"/></button><span v-if="!overview" class="pa-status" :class="{connected:connected>0}">{{busy?'正在更新':connected?connected+' 项汇总':'待绑定业务数据'}}</span><nav v-if="marketing&&type==='trend'" class="market-range" aria-label="趋势期间"><button v-for="days in ([7,30,90] as const)" :key="days" :aria-pressed="marketingDays===days" @click="marketingDays=days">近{{days}}天</button></nav></header>
 <p v-if="!overview&&type!=='kpi'&&first?.formulaNote" class="pa-formula-note pa-formula-summary">{{first.formulaNote}}</p><div v-if="error" class="pa-error" role="alert">{{error}} <button @click="load">重新读取</button></div>
 <RegionMap v-else-if="marketing&&type==='composition'&&widget.analysis.dimension==='region'&&!busy&&['CONNECTED','EMPTY','PARTIAL'].includes(first?.status)" :points="points" :page="page" :pages="Math.ceil((first?.points?.total||0)/pageSize)"/>
 <div v-else-if="marketing&&type==='kpi'&&!headline" class="marketing-comparison"><table><thead><tr><th>核心指标</th><th>本期</th><th>对比期</th><th>变化</th></tr></thead><tbody><tr v-for="m in metrics" :key="m.id"><th>{{m.label}}</th><td>{{value(m).text}} {{value(m).unit}}</td><td>{{m.previous!=null?value({...m,value:m.previous}).text+' '+value({...m,value:m.previous}).unit:'—'}}</td><td>{{m.previous!=null&&m.previous!==0&&m.value!=null?number((m.value-m.previous)/Math.abs(m.previous)*100,1)+'%':'—'}}</td></tr></tbody></table></div>
 <div v-else-if="marketing&&type==='ranking'&&hasData" class="marketing-comparison market-ranking">
  <table><thead><tr><th>排名</th><th>分类</th><th>{{activeAnalysis.metrics[0]?.aggregation==='count'?'数量':first.label}}</th><th v-if="activeAnalysis.metrics[0]?.aggregation==='count'">占比</th></tr></thead>
   <tbody><tr v-for="(row,index) in points" :key="row.id"><td>{{(page-1)*pageSize+index+1}}</td><th scope="row"><button @click="inspectRank(index)">{{row.label}}</button></th><td>{{number(row.value,first.precision)}} {{first.unit}}</td><td v-if="activeAnalysis.metrics[0]?.aggregation==='count'">{{row.value!=null&&first.value>0?number(row.value/first.value*100,1)+'%':'—'}}</td></tr></tbody>
  </table>
 </div>
 <div v-else-if="marketing&&type==='composition'&&widget.analysis.dimension==='level'&&ringValid" class="market-profile">
  <div class="market-profile-top"><svg viewBox="0 0 100 100" role="img" aria-label="当前页客户等级占比"><circle v-for="segment in ringSegments" :key="segment.id" cx="50" cy="50" r="37" pathLength="100" transform="rotate(-90 50 50)" fill="none" stroke-width="13" :stroke="segment.color" :stroke-dasharray="segment.portion*100+' '+(100-segment.portion*100)" :stroke-dashoffset="-segment.offset*100"/></svg>
   <ul><li v-for="segment in ringSegments" :key="segment.id"><i :style="{background:segment.color}"/>{{segment.label}}<b>{{number(segment.value,first.precision)}} {{first.unit}}</b></li></ul></div>
  <div v-for="segment in ringSegments" :key="segment.id" class="market-profile-row"><span>{{segment.label}}</span><span class="market-track"><i :style="{width:(segment.portion*100)+'%'}"/></span><b>{{number(segment.portion*100,1)}}%</b></div>
 </div>
 <PortalRanking v-else-if="ranking" :period="rankPeriod" :historical="to!==shanghaiToday()" :points="points" :unit="first.unit" :precision="first.precision" :offset="(page-1)*pageSize" :state="busy?'正在读取排行':first.status==='EMPTY'||first.status==='CONNECTED'?'当前期间暂无排行':states[first.status]||'暂无排行'" @select="rankPeriod=$event" @inspect="inspectRank"/>
 <PortalPanoramaPanel v-else-if="panorama&&widget.appearance?.desktopPanel&&widget.appearance.desktopPanel!=='standard'" :kind="widget.appearance.desktopPanel" :metrics="metrics" :points="widget.analysis.chart==='segmented'?bands:points" :values="formatted" :readings="readings" @inspect="openMetric"/>
 <div v-else-if="desk&&type==='kpi'" class="desk-stage-metrics" :class="{'is-rows':widget.analysis.kpiLayout==='rows'}">
  <button v-for="m in metrics" :key="m.id" type="button" @click="openMetric($event,m)"><Icon :name="(softIcons&&m.icon)||metricIcon(m.label,widget.appearance?.icon)"/><strong>{{value(m).text}}<small>{{value(m).unit}}</small></strong><span>{{m.label}}</span></button>
 </div><div v-else-if="overview&&type==='kpi'" class="po-kpis"><article v-for="m in metrics" :key="m.id" :title="m.formulaNote||m.description"><router-link v-if="path(m)" :to="path(m)!">{{m.label}}</router-link><span v-else>{{m.label}}</span><strong :key="dynamic?value(m).text:undefined" :class="{'portal-reading':m.value!=null}">{{value(m).text}}<small>{{value(m).unit}}</small></strong><em v-if="m.status!=='CONNECTED'">{{states[m.status]}}</em></article></div><PortalMobileMetrics v-else-if="mobile&&compact&&type==='kpi'" :metrics="metrics" :source-path="path"/>
 <PortalMetricOverview v-else-if="type==='kpi'&&widget.analysis.kpiLayout==='overview'" :metrics="metrics" :source-path="path"/>
 <div v-else-if="type==='kpi'&&widget.analysis.kpiLayout==='rows'" class="pa-ledger-metrics"><article v-for="m in metrics" :key="m.id"><div><span>{{m.label}}</span><p v-if="m.formulaNote">{{m.formulaNote}}</p><small v-if="m.scopeNote&&(subject?.person||subject?.organization||subject?.position)">{{m.scopeNote}}</small></div><div><strong :key="dynamic?value(m).text:undefined" :class="{'portal-reading':m.value!=null}">{{value(m).text}}<small>{{value(m).unit}}</small></strong><em>{{states[m.status]}}</em></div></article></div>
 <div v-else-if="type==='composition'&&widget.analysis.chart==='stages'" class="pa-stage-flow" :style="{'--stage-count':stageRows.length}"><article v-for="(stage,si) in stageRows" :key="stage.label"><span>{{stage.label}}</span><strong>{{number(stage.value,first?.precision)}}<small>{{first?.unit}}</small></strong><div class="pa-stage-track"><i :style="{width:Number(first?.value)>0?Math.min(100,Number(stage.value)/Number(first.value)*100)+'%':'0%',background:operations?barColor(stage.label,Number(si)):overview?['#97aabd','#7298b7',color,'#508686','#8ba18a'][Number(si)%5]:undefined}"/></div></article><p v-if="first?.status==='DENIED'||first?.status==='UNATTRIBUTED'">{{states[first?.status]}}</p></div>
 <div v-else-if="type==='kpi'" class="pa-kpis" :style="{'--metric-count':Math.min(6,metrics.length)}"><article v-for="m in metrics" :key="m.id" class="pa-kpi"><div class="pa-label">{{m.label}}<router-link v-if="path(m)" :to="path(m)!" title="打开来源台账">↗</router-link></div><div class="pa-number">{{value(m).text}}<small>{{value(m).unit}}</small></div><p v-if="m.formulaNote" class="pa-formula-note">{{m.formulaNote}}</p><p v-if="m.scopeNote&&(subject?.person||subject?.organization||subject?.position)" class="pa-formula-note">{{m.scopeNote}}</p><div class="pa-comparison"><template v-if="change(m)!==null"><b :class="{good:(change(m)!>=0)===(m.direction!=='lower')}">{{change(m)!>=0?'↑':'↓'}} {{number(Math.abs(change(m)!),1)}}%</b><span>同比</span></template><span v-else>{{m.status==='UNATTRIBUTED'?'暂不能分摊到当前对象':m.status==='PENDING'?'待接入权威数据':m.timeMode==='snapshot'?snapshotText(m):m.previous===0?'同期基数为零':['CONNECTED','EMPTY'].includes(m.status)?'同期暂无可比数据':states[m.status]}}</span></div><span v-if="['PARTIAL','DENIED','INVALID'].includes(m.status)" class="pa-domain-state" :class="m.status.toLowerCase()">{{states[m.status]}}</span></article></div>
 <PortalCompareTrend :smooth="marketing" :area="marketing&&widget.analysis.chart==='area'" :month="variant&&monthlyTrend?to.slice(0,7):undefined" :dynamic="dynamic" v-else-if="comparing" :metrics="metrics" :accent="operations?operationsPalette[0]!:color" :title="widget.title"/>
 <template v-else-if="type==='trend'"><div v-if="!overview" class="pa-chart-meta"><div><span>{{first?.label}}</span><strong>{{value(first).text}} <small>{{value(first).unit}}</small></strong></div><span>{{first?.timeMode==='snapshot'?'当前快照':from+' — '+to}}</span></div><div class="pa-plot"><svg viewBox="0 0 640 225" :role="dynamic&&hasData?'group':'img'" :aria-label="widget.title+'，'+(hasData?'真实业务数据':'暂无可绘制数据')"><defs><linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" :stop-color="color" stop-opacity=".19"/><stop offset="100%" :stop-color="color" stop-opacity=".01"/></linearGradient></defs><g v-for="i in 4" :key="i"><line x1="62" x2="608" :y1="36+(i-1)*50" :y2="36+(i-1)*50" stroke="#e9eef6" stroke-dasharray="4 5"/><text v-if="hasData" x="53" :y="40+(i-1)*50" text-anchor="end">{{number((max-(i-1)*extent/3)/ (Math.max(Math.abs(max),Math.abs(min))>=10000?10000:1),1)}}</text></g><template v-if="hasData"><text x="64" y="20">单位：{{Math.max(Math.abs(max),Math.abs(min))>=10000?'万':''}}{{first.unit}}</text><template v-if="widget.analysis.chart==='bar'"><template v-for="(p,i) in points" :key="i"><rect v-if="p.value!==null" :x="x(i)-Math.min(16,220/points.length)" :y="Math.min(y(Number(p.value)||0),y(0))" :width="Math.min(32,440/points.length)" :height="Math.max(1,Math.abs(y(Number(p.value)||0)-y(0)))" rx="3" :fill="color"><title>{{p.label}}：{{number(p.value,first.precision)}} {{first.unit}}</title></rect></template></template><template v-else><polygon :points="area" :fill="'url(#'+gradientId+')'"/><polyline pathLength="1" class="portal-series-line" :points="line" fill="none" :stroke="color" stroke-width="2.6" stroke-linejoin="round"/><template v-for="(p,i) in points" :key="i"><circle v-if="p.value!==null" :cx="x(i)" :cy="y(Number(p.value)||0)" r="3.2" fill="white" :stroke="color" stroke-width="2"><title>{{p.label}}：{{number(p.value,first.precision)}} {{first.unit}}</title></circle></template></template><template v-for="(p,i) in points" :key="i"><text v-if="i===0||i===points.length-1||i%Math.max(1,Math.ceil(points.length/7))===0" :x="x(i)" y="212" text-anchor="middle">{{p.label}}</text></template><PortalTrendCursor v-if="dynamic&&cursorSamples.length" :samples="cursorSamples" :title="widget.title" :left="62" :right="608" :top="36" :bottom="186"/></template></svg><div v-if="!hasData" class="pa-chart-empty"><Icon name="chart"/><b>{{busy?'正在读取趋势':first?.status==='PENDING'?'连接数据后呈现经营趋势':'当前期间暂无可绘制数据'}}</b><span>{{first?.status==='DENIED'?'需要对应台账和字段权限':'按真实日期汇总 · 支持同比分析'}}</span></div></div></template>
 <template v-else-if="['ranking','composition'].includes(type)"><div v-if="!overview" class="pa-chart-meta"><div><span>{{type==='ranking'?'按指标从高到低排列':'当前页分类 · '+first?.label}}</span><strong>{{value(first).text}} <small>{{value(first).unit}}</small></strong></div><span>{{first?.timeMode==='snapshot'?'当前快照':'所选期间'}}</span></div><div v-if="desk&&widget.analysis.chart==='segmented'&&(!hasData||ringValid)" class="desk-aging-bars">
  <div v-for="b in bands" :key="b.label"><span>{{b.label}}</span><i class="desk-stock-track"><i :style="{width:(ringSum>0?Number(b.value)/ringSum*100:0)+'%'}"/></i><b>{{number(b.value,first?.precision)}} <small>{{first?.unit}}</small></b></div>
 </div><div v-else-if="widget.analysis.chart==='segmented'&&(!hasData||ringValid)" class="pb-aging">
 <svg v-if="operations" class="op-aging-gauge" viewBox="0 0 240 130" role="img" :aria-label="widget.title">
  <path d="M20 112 A100 100 0 0 1 220 112" fill="none" stroke="var(--sys-line)" stroke-width="22" stroke-linecap="round"/>
  <path v-for="b in agingArcs" :key="b.label" d="M20 112 A100 100 0 0 1 220 112" pathLength="100" fill="none" :stroke="b.color" stroke-width="22" :stroke-dasharray="b.size+' 100'" :stroke-dashoffset="-b.offset"><title>{{b.label}} · {{number(b.value)}} {{first.unit}}</title></path>
  <g v-if="agingArcs.length"><circle cx="20" cy="112" r="11" :fill="agingArcs[0]?.color"/><circle cx="220" cy="112" r="11" :fill="agingArcs.at(-1)?.color"/></g>
  <text x="120" y="87" text-anchor="middle" class="op-gauge-unit">{{first.unit==='元'?'金额 / 万元':first.unit}}</text>
  <text x="120" y="113" text-anchor="middle" class="op-gauge-total">{{ringValid?number(first.unit==='元'?ringSum/10000:ringSum):hasData&&ringSum===0||first?.status==='EMPTY'?'0':'—'}}</text>
 </svg><div v-else class="pb-aging-track" role="img" :aria-label="widget.title"><i v-for="b in bands" :key="b.label" :title="b.label+' '+number(b.value)+' '+first?.unit" :style="{width:(ringSum>0?Number(b.value)/ringSum*100:0)+'%',background:b.color}"/></div>
 <div class="pb-aging-legend"><div v-for="b in bands" :key="b.label"><span><i :style="{background:b.color}"/>{{b.label}}</span><strong>{{b.value==null?'—':first.unit==='元'?number(Number(b.value)/10000):number(b.value,first.precision)}} <small>{{first.unit==='元'?'万元':first.unit}}</small></strong></div></div>
 </div><div v-else-if="ringRequested&&(ringValid||!hasData)" class="pa-ring-panel"><div class="pa-ring-visual"><svg viewBox="0 0 220 220" role="img" :aria-label="widget.title+'，当前页分类构成'"><circle cx="110" cy="110" :r="widget.analysis.chart==='pie'?46:78" fill="none" stroke="#edf1f7" :stroke-width="widget.analysis.chart==='pie'?92:25"/><template v-if="ringValid"><circle v-for="(p,i) in ringSegments.filter(s=>s.portion>0)" :key="i" cx="110" cy="110" :r="widget.analysis.chart==='pie'?46:78" fill="none" :class="{'portal-muted-arc':selectedSegment&&selectedSegment!==p}" :stroke="p.color" :stroke-width="widget.analysis.chart==='pie'?92:25" pathLength="100" :stroke-dasharray="(p.portion*100)+' '+(100-p.portion*100)" :stroke-dashoffset="-p.offset*100" transform="rotate(-90 110 110)" tabindex="0"><title>{{p.label}}：{{number(p.value,first.precision)}} {{first.unit}}（本页 {{number(p.portion*100,1)}}%）</title></circle></template><template v-if="widget.analysis.chart!=='pie'||!ringValid"><text x="110" y="106" text-anchor="middle" class="pa-ring-total">{{ringValid?number(selectedSegment?.value??ringSum,first.precision):'—'}}</text><text x="110" y="129" text-anchor="middle" class="pa-ring-label">{{ringValid?(selectedSegment?number(selectedSegment.portion*100,1)+'%':'本页合计')+' · '+first.unit:states[first?.status]||'暂无数据'}}</text></template></svg></div><div v-if="ringValid" class="pa-ring-legend"><component :is="dynamic?'button':'div'" v-for="(p,i) in ringSegments" :key="i" :type="dynamic?'button':undefined" :aria-pressed="dynamic?selectedSegmentIndex===i:undefined" @click="dynamic&&toggleSegment(i)"><i :style="{background:p.color}"/><span :title="p.label">{{p.label}}</span><b>{{number(p.value,first.precision)}}</b><small>{{number(p.portion*100,1)}}%</small></component></div><p v-else class="pa-ring-empty">{{first?.status==='PENDING'?'数据接入后显示真实构成':'当前期间暂无分类记录'}}</p></div><div v-else-if="hasData" class="pa-bars"><p v-if="ringRequested&&!ringValid" class="pa-ring-empty">存在负值、缺失值或合计为零，按实际数值展示条形分布</p><div v-for="(p,i) in points" :key="i" class="pa-bar-row"><div><i v-if="type==='ranking'">{{(page-1)*pageSize+i+1}}</i><span :title="p.label">{{p.label}}</span><b>{{number(p.value,first.precision)}} <small>{{first.unit}}</small></b></div><div class="pa-bar-track"><span :style="{width:Math.abs(Number(p.value)||0)/barMax*100+'%',background:overview?barColor(p.label,i):type==='composition'?palette[i%palette.length]:undefined}"/></div></div></div><div v-else class="pa-no-groups"><Icon name="chart"/><b>{{busy?'正在读取分类统计':first?.status==='PENDING'?'绑定分类字段，发现业务结构':first?.status==='DENIED'?'此分析的数据权限受限':'当前期间暂无分类数据'}}</b><span>可按部门、负责人、客户等级或台账字段配置</span></div></template>
 <div v-else-if="type==='targets'" class="pa-goals"><article v-for="m in metrics" :key="m.id"><div><b>{{m.label}}</b><span>{{percent(m)!==null?number(percent(m),1)+'%':m.target==null?'待设目标':states[m.status]}}</span></div><div class="pa-goal-values"><strong>{{value(m).text}} <small>{{value(m).unit}}</small></strong><span>{{m.direction==='lower'?'预算 / 上限':'目标'}} {{number(m.target,m.precision)}} {{m.unit}}</span></div><div class="pa-progress"><span :style="{width:Math.max(0,Math.min(100,percent(m)||0))+'%'}" :class="{over:m.direction==='lower'&&(percent(m)||0)>100}"/></div><small>{{m.direction==='lower'?'按配置预算上限对照':'按后台配置的期间目标对照'}} · {{m.timeMode==='snapshot'?snapshotText(m):'所选期间'}}</small></article></div>
 <div v-else-if="type==='risks'" class="pa-risks"><article v-for="m in metrics" :key="m.id" :class="warning(m)"><span class="pa-risk-icon"><Icon :name="warning(m)==='warn'?'bell':'shield'"/></span><div><b>{{m.label}}</b><p>{{warning(m)==='unknown'?states[m.status]:warning(m)==='unset'?'尚未配置预警阈值':(m.direction==='lower'?'高于 ':'低于 ')+number(m.warning,m.precision)+' '+m.unit+' 时提醒'}}</p></div><strong>{{warning(m)==='warn'?'需关注':warning(m)==='ok'?'范围内':'—'}}</strong></article></div>
 <p v-for="m in metrics.filter((m:any)=>m.versionWarning)" :key="'versions-'+m.id" class="pa-warning" role="status">{{m.label}}：{{m.versionWarning}}。实际纳入版本：{{m.includedVersions?.join('、')}}。</p>
 <PageBar v-if="!comparing&&['trend','ranking','composition'].includes(type)&&widget.analysis.chart!=='stages'&&first?.points?.total>(overview?pageSize:0)" v-model:page="page" v-model:page-size="pageSize" :total="first.points.total" :busy="busy" @change="load"/>
 <footer :id="panorama?gradientId+'-info':undefined" :popover="panorama?'auto':undefined" :class="{'pb-source':overview,'pc-source-popover':panorama}"><button v-if="panorama" class="pc-info-close" type="button" :popovertarget="gradientId+'-info'" popovertargetaction="hide" aria-label="关闭指标口径">×</button><span v-if="!overview"><i :class="{live:connected>0}"/>{{connected?'当前授权范围':'权威数据待接入'}}<template v-if="result?.readAt"> · {{new Date(result.readAt).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})}} 更新</template></span><details :open="panorama||undefined"><summary>指标口径</summary><div class="pa-definitions"><section v-for="m in metrics" :key="m.id"><b>{{m.label}} · {{states[m.status]}}</b><p>{{m.description}}</p><p v-if="m.source">来源：{{m.source}} · {{m.timeMode==='snapshot'?snapshotText(m):queryFrom+' 至 '+to}}<template v-if="m.currency"> · {{m.currency}}</template></p><p v-if="m.missingValues">{{m.missingValues}} 条缺少参与计算的字段，未作为零参与计算。</p><p v-if="m.message">{{m.message}}</p><router-link v-if="path(m)" :to="path(m)!">打开来源台账 →</router-link></section><p>未接入不表示零。台账须统一币种与计量单位；快照台账不得重复累计多个时点。趋势仅展示实际有记录的日期。{{previousMonth?'较上月按上月对应期间计算。':'同比为上年相同日期范围。'}}目标适用于当前所选期间。</p><small v-if="result?.readAt">读取于 {{formatDate(result.readAt)}}</small></div></details></footer>
</section></template>
<style scoped>
.pa.pa-overview>header{padding:16px 20px 3px}.pa.pa-overview .pa-status{display:none}.pa.pa-overview>footer{padding:9px 20px}.pa.pa-overview:has(details[open]){height:auto!important;overflow:visible}

.pa-formula-note{font-size:11px;line-height:1.6;color:#7c8da6;margin:8px 0 0;overflow-wrap:anywhere}.pa-formula-summary{margin:0 24px 10px}
.pa-warning{font-size:11px;line-height:1.7;color:#8b6d39;background:#fffaf0;border-radius:6px;margin:10px 18px;padding:10px 12px;overflow-wrap:anywhere}

.pa.kpi>header{padding:16px 20px 6px}.pa.kpi .pa-kpis{padding:8px 8px 14px}.pa.kpi .pa-number{margin:12px 0 9px}.pa.kpi .pa-kpi{padding:6px 18px}.pa.targets .pa-goals article{padding:12px 0 8px}.pa.targets .pa-goal-values{margin:7px 0}.pa.targets .pa-goals article>small{line-height:1.4}.pa.risks .pa-risks article{padding:13px 0}.pa.trend .pa-plot{min-height:170px}.pa>footer details[open]{flex-basis:100%}.pa:has(details[open])>footer{flex-wrap:wrap}.pa-goals,.pa-risks{overflow:auto}

.pa{min-width:0;background:var(--widget-background,#fff);border:1px solid var(--widget-border,#e3eaf4);border-radius:10px;display:flex;flex-direction:column;position:relative;overflow:hidden;color:#293e5c}.pa>header{padding:20px 22px 8px;display:flex;align-items:center;justify-content:space-between;gap:10px}.pa>header>div{display:flex;align-items:center;gap:9px;min-width:0}.pa-mark{height:14px;width:3px;border-radius:2px;background:var(--pa-accent);flex-shrink:0}.pa h2{font-size:14px;line-height:1.5;font-weight:600;margin:0;overflow-wrap:anywhere}.pa-status{font-size:10px;color:#8795a9;background:#f3f5f8;padding:4px 7px;border-radius:4px;white-space:nowrap}.pa-status.connected{background:#eef5fc;color:#5576ab}.pa-kpis{display:grid;grid-template-columns:repeat(var(--metric-count),minmax(0,1fr));padding:12px 8px 18px}.pa-kpi{padding:9px 19px 4px;border-right:1px solid #edf1f7;min-width:0}.pa-kpi:last-child{border-right:0}.pa-label{font-size:12px;display:flex;justify-content:space-between;gap:6px;color:#63748b}.pa-label a{color:#9aaac1;text-decoration:none}.pa-number{font-size:29px;letter-spacing:-.7px;font-weight:650;font-variant-numeric:tabular-nums;margin:15px 0 11px;white-space:nowrap;line-height:1.2}.pa-number small{font-size:11px;font-weight:400;margin-left:5px;letter-spacing:0;color:#8191a8}.pa-comparison{font-size:10px;display:flex;align-items:center;gap:5px;color:#96a1b1;min-height:16px}.pa-comparison b{font-weight:500;color:#ca794f}.pa-comparison .good{color:#289887}.pa-domain-state{display:inline-block;font-size:9px;color:#9aa6b8;margin-top:12px}.pa-domain-state.connected{color:#72958b}.pa-domain-state.partial,.pa-domain-state.denied{color:#b18c55}.pa-chart-meta{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:16px 22px 0}.pa-chart-meta>div>span{font-size:10px;color:#8d9aaf;display:block}.pa-chart-meta strong{font-size:24px;font-weight:600;display:block;margin-top:6px;letter-spacing:-.5px}.pa-chart-meta strong small{font-size:10px;font-weight:400;color:#9aa9be;letter-spacing:0}.pa-chart-meta>span{font-size:10px;color:#8d9aaf}.pa-plot{position:relative;margin:8px 14px 0;min-height:190px;flex:1;display:grid;align-items:center}.pa-plot>svg{width:100%;max-height:240px}.pa-plot text{font-family:inherit;font-size:9px;fill:#8f9db1}.pa-chart-empty{position:absolute;inset:15px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:9px;background:linear-gradient(90deg,transparent,#ffffffd6,transparent);pointer-events:none}.pa-chart-empty svg,.pa-no-groups>svg{width:30px;height:30px;color:#aebfda}.pa-chart-empty b,.pa-no-groups b{font-size:12px;font-weight:500;color:#7e91ad}.pa-chart-empty span,.pa-no-groups>span{font-size:10px;color:#a1afc2}.pa-bars{padding:10px 22px 18px;max-height:370px;overflow:auto;flex:1}.pa-bar-row{padding:12px 0 0}.pa-bar-row>div:first-child{display:flex;align-items:center;gap:8px;font-size:11px}.pa-bar-row i{font-size:10px;font-style:normal;background:#f0f4fc;color:#6684b8;width:20px;line-height:20px;text-align:center;border-radius:4px}.pa-bar-row>div>span{max-width:55%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;color:#617792}.pa-bar-row b{font-size:11px;margin-left:auto;font-weight:500}.pa-bar-row b small{font-size:9px;color:#9aa7ba;font-weight:400}.pa-bar-track{height:7px;border-radius:4px;background:#f2f5fa;margin:8px 0 2px;overflow:hidden}.pa-bar-track>span{display:block;height:100%;background:var(--pa-accent);border-radius:4px;opacity:.78;max-width:100%!important}.pa-no-groups{min-height:206px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:24px;flex:1;text-align:center}.pa-goals{padding:4px 22px 12px;flex:1}.pa-goals article{padding:17px 0 12px;border-bottom:1px solid #f0f3f8}.pa-goals article:last-child{border:0}.pa-goals article>div:first-child{display:flex;justify-content:space-between;font-size:11px;gap:8px}.pa-goals b{font-weight:500}.pa-goals article>div:first-child>span{color:#6c89b8;font-size:10px}.pa-goal-values{display:flex;justify-content:space-between;align-items:end;gap:12px;margin:10px 0}.pa-goal-values strong{font-size:20px;font-weight:550}.pa-goal-values small{font-size:10px;font-weight:400;color:#8a9bb4}.pa-goal-values>span,.pa-goals article>small{font-size:9px;color:#9ba9bb}.pa-progress{height:6px;border-radius:6px;background:#edf2fa;overflow:hidden;margin-bottom:7px}.pa-progress span{height:100%;display:block;background:var(--pa-accent);border-radius:6px}.pa-progress span.over{background:#d88d54}.pa-risks{padding:8px 22px 16px;flex:1}.pa-risks article{display:flex;align-items:center;gap:10px;padding:17px 0;border-bottom:1px solid #eff2f7}.pa-risks article:last-child{border:0}.pa-risk-icon{display:grid;place-items:center;border-radius:7px;background:#f2f5fa;width:30px;height:32px;flex-shrink:0;color:#95a6bc}.pa-risk-icon svg{width:15px;height:15px}.pa-risks b{font-size:11px;font-weight:500}.pa-risks p{font-size:9px;color:#96a5b8;margin:6px 0 0;line-height:1.5}.pa-risks strong{font-size:10px;color:#9aa8ba;margin-left:auto;white-space:nowrap;font-weight:400}.pa-risks .warn strong{color:#c0833d}.pa-risks .warn .pa-risk-icon{background:#fff6e8;color:#c6914c}.pa-risks .ok strong{color:#469987}.pa>footer{margin-top:auto;border-top:1px solid #f0f3f8;display:flex;justify-content:space-between;align-items:start;gap:10px;padding:11px 22px;font-size:9px;color:#9caabe}.pa footer>span{white-space:nowrap;line-height:18px}.pa footer>span i{display:inline-block;width:5px;height:5px;background:#b6c1d2;border-radius:50%;margin-right:5px}.pa footer>span i.live{background:#72ab9a}.pa footer details{min-width:0;flex:1;text-align:right}.pa footer summary{cursor:pointer;color:#8198b9;line-height:18px}.pa-definitions{text-align:left;font-size:10px;line-height:1.8;color:#7c8ea7;padding:12px 0}.pa-definitions section{border-bottom:1px solid #edf1f6;padding:10px 0}.pa-definitions p{margin:6px 0}.pa-definitions a{color:#5075b4;text-decoration:none}.pa :deep(.page-bar){padding:10px 22px;font-size:10px;border-top:1px solid #f2f4f8}.pa :deep(.page-bar select){font-size:10px}.pa-error{color:#b26969;background:#fff7f7;margin:12px 20px;padding:14px;font-size:12px}.pa-error button{border:0;background:none;color:#667ca0;cursor:pointer}.mobile .pa-kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:16px 0}.mobile .pa-kpi:nth-child(2n){border:0}.mobile .pa-number{font-size:26px}.mobile>header{padding:18px 17px 6px}.mobile .pa-chart-meta{padding:14px 18px 0}.mobile .pa-chart-meta>span{max-width:105px;text-align:right;line-height:1.6}.mobile .pa-kpi{padding:8px 16px}.mobile .pa-plot{margin:10px 0 0}.mobile footer{padding:10px 16px}.mobile .pa-bars,.mobile .pa-risks,.mobile .pa-goals{padding-left:18px;padding-right:18px}@media(min-width:700px) and (max-width:1400px){.pa-number{font-size:25px}.pa-kpi{padding:8px 14px}.pa-chart-meta>span{font-size:9px}}

.pa-ring-panel{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:8px 22px 20px;flex:1;min-height:0}.pa-ring-visual{width:170px;max-width:100%;margin:auto;flex:none}.pa-ring-visual svg{display:block;width:100%}.pa-ring-total{fill:#2b4263;font-size:23px;font-weight:650;font-variant-numeric:tabular-nums}.pa-ring-label{fill:#8d9aaf;font-size:10px}.pa-ring-legend{flex:1;min-width:140px;max-height:160px;overflow:auto}.pa-ring-legend>:is(div,button){display:flex;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid #f0f3f8;font-size:11px}.pa-ring-legend i{width:7px;height:7px;border-radius:2px;flex:none}.pa-ring-legend span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#667a95}.pa-ring-legend b{font-size:11px;font-weight:550;color:#344d6f}.pa-ring-legend small{font-size:10px;color:#93a1b5;min-width:38px;text-align:right}.pa-ring-empty{font-size:11px;line-height:1.8;color:#93a2b7;text-align:center;width:100%;margin:0}.pa-ring-visual circle:focus-visible{outline:none;opacity:.72}.mobile .pa-ring-panel{padding:8px 18px 18px}.mobile .pa-ring-visual{width:170px}
.pa>header,.pa-chart-meta,.pa>footer,.pa>:deep(.page-bar){flex-shrink:0}.pa-ring-panel{overflow:auto}.pa.ranking .pa-bars{min-height:0}.pa.kpi .pa-kpis{overflow:auto}

.pa-stage-flow{display:grid;grid-template-columns:repeat(var(--stage-count),minmax(0,1fr));gap:10px;padding:4px 23px 22px}.pa-stage-flow article{position:relative;padding:14px 14px 12px;border:1px solid #e5ecf6;border-radius:9px;background:linear-gradient(145deg,#f5f9ff,#fff);min-width:0}.pa-stage-flow article>span:not(.pa-stage-index){display:block;font-size:12px;color:#4d6a91;font-weight:500}.pa-stage-index{font-size:10px;color:#9bb0cc;display:block;margin-bottom:10px;letter-spacing:1px}.pa-stage-flow strong{display:block;font-size:27px;font-weight:600;color:#284e85;margin:13px 0}.pa-stage-flow strong small{font-size:10px;font-weight:400;color:#8c9eb7;margin-left:6px}.pa-stage-track{height:3px;border-radius:3px;background:#e6edf7;overflow:hidden}.pa-stage-track i{display:block;height:100%;background:var(--pa-accent);border-radius:3px}.pa-stage-flow>p{grid-column:1/-1;font-size:11px;color:#8f9eb6}.pa-ledger-metrics{padding:0 22px 14px}.pa-ledger-metrics article{display:flex;align-items:center;justify-content:space-between;gap:20px;border-bottom:1px solid #edf1f7;padding:13px 0}.pa-ledger-metrics article:last-child{border:0}.pa-ledger-metrics article>div:first-child{min-width:0}.pa-ledger-metrics article>div:last-child{flex:none;text-align:right}.pa-ledger-metrics article>div>span{font-size:12px;color:#45628a;font-weight:500}.pa-ledger-metrics p,.pa-ledger-metrics article>div>small{font-size:10px;line-height:1.65;color:#8a9cb6;margin:5px 0 0;display:block}.pa-ledger-metrics strong{font-size:22px;font-weight:600;color:#315784;white-space:nowrap}.pa-ledger-metrics strong small{font-size:10px;color:#92a3ba;margin-left:5px;font-weight:400}.pa-ledger-metrics em{display:block;font-style:normal;font-size:9px;color:#95a5bb;margin-top:3px}.mobile .pa-stage-flow{grid-template-columns:repeat(2,minmax(0,1fr));padding:0 17px 17px}.mobile .pa-stage-flow article{padding:12px}.mobile .pa-stage-flow strong{font-size:24px}.mobile .pa-ledger-metrics{padding:0 17px 12px}.mobile .pa-ledger-metrics article{gap:12px}
/* Overview is an opt-in layout; keep existing KPI cards untouched. */
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview{background:var(--widget-background,#fff);border:1px solid var(--widget-border,#e3eaf4);border-radius:12px;box-shadow:0 3px 12px #213a5c02;overflow:hidden}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview>header{padding:14px 18px 4px}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview>footer{padding:7px 18px;border-top:1px solid var(--widget-border,#edf1f7);font-size:9px;background:transparent}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview:has(details[open]){height:auto;overflow:visible}
</style>
<style scoped>
.pa-kpi-rows{container-type:inline-size}
@container (min-width:700px){.pa-ledger-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:28px}.pa-ledger-metrics article{align-items:flex-start}.pa-ledger-metrics article:nth-last-child(-n+2){border-bottom:0}}
@container (min-width:1000px){.pa-ledger-metrics{grid-template-columns:repeat(3,minmax(0,1fr))}.pa-ledger-metrics article:nth-last-child(-n+3){border-bottom:0}}
/* Overview is an opt-in layout; keep existing KPI cards untouched. */
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview{background:var(--widget-background,#fff);border:1px solid var(--widget-border,#e3eaf4);border-radius:12px;box-shadow:0 3px 12px #213a5c02;overflow:hidden}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview>header{padding:14px 18px 4px}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview>footer{padding:7px 18px;border-top:1px solid var(--widget-border,#edf1f7);font-size:9px;background:transparent}
.pd-focus:is(.ep-portal-page,.pd-mobile) .pa.kpi.pa-overview:has(details[open]){height:auto;overflow:visible}
</style>
