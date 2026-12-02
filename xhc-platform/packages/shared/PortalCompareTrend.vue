<script setup lang="ts">
import PortalTrendCursor from './PortalTrendCursor.vue'
import {computed,ref,watch,useId} from 'vue'
const props=defineProps<{smooth?:boolean;area?:boolean;metrics:any[];accent:string;title:string;month?:string;dynamic?:boolean}>()
const colors=computed(()=>[props.accent,props.month?'#8064cf':'#079983','#ba8848'])
const labels=computed<string[]>(()=>{
 if(props.month){
  const end=new Date(props.month+'-01T00:00:00Z')
  return Array.from({length:6},(_,i)=>new Date(Date.UTC(end.getUTCFullYear(),end.getUTCMonth()-5+i,1)).toISOString().slice(0,7))
 }
 return Array.from(new Set<string>(props.metrics.flatMap(m=>(m.points?.items||[]).map((p:any)=>String(p.label))))).sort()
})
const series=computed(()=>props.metrics.map((m,i)=>({name:m.label,color:colors.value[i],unit:m.unit,status:m.status,
 points:(m.points?.items||[]).filter((p:any)=>p.value!=null).map((p:any)=>({x:labels.value.indexOf(String(p.label)),y:Number(p.value),label:p.label}))})))
const values=computed(()=>series.value.flatMap(s=>s.points.map((p:any)=>p.y)))
const lo=computed(()=>Math.min(0,...values.value)),hi=computed(()=>Math.max(0,...values.value))
const unitScale=computed(()=>Math.max(hi.value,Math.abs(lo.value))>=10000&&props.metrics[0]?.unit==='元'?10000:1)
function timestamp(label:string){return Date.parse((label.length===7?label+'-01':label)+'T00:00:00Z')}
const plot=ref<HTMLDivElement>()
const size=ref({width:0,height:0})
watch(plot,(element,_,onCleanup)=>{
 if(!element)return
 const measure=new ResizeObserver(([entry])=>{
  const {width,height}=entry.contentRect
  size.value={width,height}
 })
 measure.observe(element)
 onCleanup(()=>measure.disconnect())
},{flush:'post'})
const format=(v:number)=>(Number((v/unitScale.value).toFixed(2))||0).toLocaleString('zh-CN')
const ticks=computed(()=>Array.from({length:4},(_,i)=>format(hi.value+(lo.value-hi.value)*i/3)))
const left=computed(()=>Math.max(32,...ticks.value.map(label=>label.length*7+8)))
const right=computed(()=>Math.max(left.value+1,size.value.width-24))
const top=22
const bottom=computed(()=>Math.max(top+1,size.value.height-23))
function x(i:number){
 const dates=labels.value
 if(dates.length<2)return (left.value+right.value)/2
 const first=timestamp(dates[0]),last=timestamp(dates[dates.length-1])
 return left.value+(timestamp(dates[i])-first)/(last-first)*(right.value-left.value)
}
const y=(v:number)=>bottom.value-(v-lo.value)/(hi.value-lo.value||1)*(bottom.value-top)
const dateTicks=computed(()=>{
 const dates=labels.value
 if(!dates.length)return []
 const width=props.month?32:50
 const ticks=[0]
 for(let i=1;i<dates.length-1;i++){
  if(x(i)-x(ticks[ticks.length-1])>=width&&x(dates.length-1)-x(i)>=width)ticks.push(i)
 }
 if(dates.length>1)ticks.push(dates.length-1)
 return ticks
})
const cursorSamples=computed(()=>labels.value.flatMap((label,i)=>{
 const values=series.value.flatMap(s=>{
  const point=s.points.find((p:{label:string})=>p.label===label)
  return point?[{y:y(point.y),color:s.color,text:s.name+' '+point.y.toLocaleString('zh-CN')+' '+s.unit}]:[]
 })
 return values.length?[{label,x:x(i),values}]:[]
}))
const current=computed(()=>props.metrics.map(m=>({id:m.id,label:m.label,unit:m.unit,value:m.points?.items?.find((p:any)=>p.label===props.month)?.value})))
const gradient=useId()
function curve(points:any[]){
 if(!points.length)return ''
 let d='M'+x(points[0].x)+','+y(points[0].y)
 for(let i=1;i<points.length;i++){
  const prev=points[i-1],next=points[i],mid=(x(prev.x)+x(next.x))/2
  d+=' C'+mid+','+y(prev.y)+' '+mid+','+y(next.y)+' '+x(next.x)+','+y(next.y)
 }
 return d
}
function coords(points:any[]){return points.map(p=>x(p.x)+','+y(p.y)).join(' ')}
</script>
<template><div class="pc-trend"><div v-if="values.length" ref="plot" class="pc-trend-plot"><svg v-if="size.width&&size.height" :role="dynamic?'group':'img'" :aria-label="title">
 <g v-for="(tick,i) in ticks" :key="i"><line :x1="left" :x2="right" :y1="top+i*(bottom-top)/3" :y2="top+i*(bottom-top)/3" stroke="var(--po-rule,#dce2e9)"/><text :x="left-6" :y="top+4+i*(bottom-top)/3" text-anchor="end">{{tick}}</text></g>
 <text x="6" y="13">{{unitScale===10000?'万元':metrics[0]?.unit}}</text>
 <defs v-if="area"><linearGradient :id="gradient" x1="0" y1="0" x2="0" y2="1" gradientUnits="objectBoundingBox"><stop offset="0" :stop-color="accent" stop-opacity=".34"/><stop offset="1" :stop-color="accent" stop-opacity=".015"/></linearGradient></defs>
 <g v-for="(s,i) in series" :key="s.name"><path v-if="area&&i===0&&s.points.length>1" :d="curve(s.points)+' L'+x(s.points[s.points.length-1].x)+','+y(0)+' L'+x(s.points[0].x)+','+y(0)+' Z'" :fill="'url(#'+gradient+')'"/><polygon v-else-if="!smooth&&i===0&&s.points.length>1" :points="x(s.points[0].x)+','+y(0)+' '+coords(s.points)+' '+x(s.points[s.points.length-1].x)+','+y(0)" :fill="s.color" fill-opacity=".07"/><path v-if="smooth" class="portal-series-line" pathLength="1" :d="curve(s.points)" fill="none" :stroke="s.color" stroke-width="2.2"/><polyline v-else pathLength="1" class="portal-series-line" :points="coords(s.points)" fill="none" :stroke="s.color" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><circle v-for="p in s.points" :key="p.label" :cx="x(p.x)" :cy="y(p.y)" r="3.1" :fill="smooth?s.color:'var(--sys-surface,#fff)'" :stroke="s.color" stroke-width="1.6"><title>{{s.name}} · {{p.label}} · {{p.y.toLocaleString('zh-CN')}} {{s.unit}}</title></circle></g>
 <text v-for="i in dateTicks" :key="labels[i]" :x="x(i)" :y="bottom+17" text-anchor="middle">{{month?Number(labels[i].slice(5))+'月':labels[i].length===10?labels[i].slice(5):labels[i]}}</text>
 <PortalTrendCursor v-if="dynamic&&cursorSamples.length" :samples="cursorSamples" :title="title" :left="left" :right="right" :top="top" :bottom="bottom"/>
 </svg></div><p v-else>所选期间暂无可绘制数据</p><div class="pc-legend"><span v-for="s in series" :key="s.name"><i :style="{background:s.color}"/>{{s.name}}<small v-if="s.status==='DENIED'">权限受限</small></span></div><div v-if="month" class="px-trend-current"><span v-for="m in current" :key="m.id">{{m.label}} <b>{{m.value==null?'—':Number(m.value/unitScale).toLocaleString('zh-CN',{maximumFractionDigits:2})}}<small v-if="m.value!=null"> {{unitScale===10000?'万元':m.unit}}</small></b></span></div></div></template>
<style scoped>.pc-trend{padding:7px 10px;min-width:0;color:var(--po-muted,#596878)}.pc-trend-plot{height:clamp(145px,12vw,182px)}.pc-trend svg{width:100%;height:100%;display:block}.pc-trend text{fill:currentColor;font:11px 'Segoe UI',sans-serif}.pc-legend{display:flex;justify-content:center;gap:12px;flex-wrap:wrap;font-size:12px}.pc-legend span{display:inline-flex;align-items:center;gap:4px}.pc-legend i{width:15px;height:3px;border-radius:4px}.pc-trend p{text-align:center}</style>
