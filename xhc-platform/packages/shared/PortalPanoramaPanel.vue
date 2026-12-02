<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import Icon from './Icon.vue'
import {metricIcon} from './portal-signals'
const props=defineProps<{kind:string;metrics:any[];points:any[];values:Record<string,{text:string;unit:string}>;readings?:Record<string,{label:string;text:string;unit:string;value:number|null}>}>()
const emit=defineEmits<{inspect:[event:MouseEvent,metric:any]}>()
const selected=ref('')
watch(()=>props.metrics,()=>{selected.value=''})
const valid=(m:any)=>['CONNECTED','EMPTY'].includes(m.status)&&m.value!=null
const count=computed(()=>props.metrics.every(valid)?props.metrics.reduce((s,m)=>s+Number(m.value),0):null)
const rows=computed(()=>props.metrics.filter(m=>(!selected.value||selected.value===m.id)&&(!valid(m)||Number(m.value)>0)))
const total=computed(()=>props.points.reduce((sum,p)=>sum+Number(p.value||0),0))
const maximum=computed(()=>Math.max(1,...props.points.map(p=>Number(p.value||0))))
const currency=computed(()=>props.metrics[0]?.unit==='元')
const scale=computed(()=>currency.value&&maximum.value>=10000?10000:1)
const unit=computed(()=>scale.value===10000?'万元':props.metrics[0]?.unit)
function amount(v:any){return v==null?'—':(Number(v)/scale.value).toLocaleString('zh-CN',{maximumFractionDigits:2})}
const performance=computed(()=>props.readings?.completion||props.readings?.score)
</script>
<template>
 <div class="px-box">
  <div v-if="kind==='progress'" class="px-minis">
   <button v-for="m in metrics" :key="m.id" @click="emit('inspect',$event,m)"><Icon :name="m.icon||metricIcon(m.label)"/><b>{{values[m.id]?.text}}</b><span>{{m.label}}</span></button>
  </div>
  <template v-else-if="kind==='alerts'">
   <div class="px-minis">
    <button v-for="m in metrics" :key="m.id" :aria-pressed="selected===m.id" @click="selected=m.id"><Icon :name="m.icon||metricIcon(m.label)"/><b>{{valid(m)?m.value:'—'}}</b><span>{{m.label}}</span></button>
    <button :aria-pressed="!selected" @click="selected=''"><Icon name="grid"/><b>{{count??'—'}}</b><span>全部</span></button>
   </div>
   <div class="px-subhead">风险事项</div>
   <button v-for="m in rows" :key="m.id" class="px-line" @click="emit('inspect',$event,m)"><Icon class="px-risk-symbol" :name="m.icon||metricIcon(m.label)"/><span>{{m.description||m.label}}</span><b>{{valid(m)?m.value+' '+m.unit:'—'}}</b></button>
   <p v-if="!rows.length">当前范围暂无预警</p>
  </template>
  <template v-else-if="kind==='exposure'">
   <strong>{{amount(metrics[0]?.value)}}<small>{{unit}}</small></strong><div v-if="total>0" class="px-stack"><i v-for="p in points" :key="p.label" :style="{width:100*Number(p.value)/total+'%'}"/></div>
   <div v-for="p in points.slice(0,5)" :key="p.label" class="px-line"><i/><span>{{p.label}}</span><b>{{amount(p.value)}} {{unit}}</b></div>
   <p v-if="!points.length">当前范围暂无分布数据</p>
  </template>
  <div v-else-if="kind==='targets'" class="px-target-table">
   <table class="po-record-table"><thead><tr><th>考核指标</th><th>实际</th><th>目标</th><th>达成率</th></tr></thead>
    <tbody><tr v-for="m in metrics" :key="m.id"><td><button type="button" @click="emit('inspect',$event,m)">{{m.label}}</button></td><td>{{values[m.id]?.text}} <small v-if="m.value!=null">{{values[m.id]?.unit}}</small></td><td>{{m.target==null?'待设置':Number(m.target).toLocaleString('zh-CN')+' '+m.unit}}</td><td><span :class="{'px-percent':m.value!=null&&Number(m.target)>0}">{{m.value!=null&&Number(m.target)>0?(Number(m.value)*100/Number(m.target)).toFixed(1)+'%':'—'}}</span></td></tr></tbody>
   </table>
  </div>
  <template v-else-if="kind==='financials'">
   <div class="px-finance-lead"><button v-for="m in metrics.filter(m=>['gross_profit','gross_margin'].includes(m.id))" :key="m.id" @click="emit('inspect',$event,m)"><small>{{m.label}}</small><strong>{{values[m.id]?.text}} <small v-if="m.value!=null">{{values[m.id]?.unit}}</small></strong></button></div>
   <button v-for="m in metrics.filter(m=>!['gross_profit','gross_margin'].includes(m.id))" :key="m.id" class="px-line" @click="emit('inspect',$event,m)"><span>{{m.label}}</span><b>{{values[m.id]?.text}} <small v-if="m.value!=null">{{values[m.id]?.unit}}</small></b></button>
  </template>
  <template v-else-if="kind==='organization'">
   <div class="px-org"><div class="px-ring" :style="{'--pct':performance?.unit==='%'?Math.min(100,Math.max(0,performance.value||0))+'%':'0%'}"><strong>{{performance?.text||'—'}}<small>{{performance?.unit}}</small></strong></div><div><small>月度绩效</small><b>{{performance?.label||'绩效结果'}}</b></div></div>
   <div v-for="k in ['per_capita','multiple']" :key="k" class="px-line"><span>{{readings?.[k]?.label||(k==='multiple'?'投入产出比':'人均产出')}}</span><b>{{readings?.[k]?.text||'—'}} {{readings?.[k]?.unit}}</b></div>
   <div v-if="metrics[0]" class="px-line"><span>{{metrics[0].label}}</span><b>{{values[metrics[0].id]?.text}} {{metrics[0].unit}}</b></div>
  </template>
 </div>
</template>
<style scoped>
.px-box{padding:4px 13px 10px;color:var(--pc-ink);min-width:0}.px-box p,.px-box small,.px-subhead{color:var(--pc-muted);font-size:11px}.px-box button{font:inherit;color:inherit;cursor:pointer}.px-minis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px}
.px-minis button{display:grid;align-content:center;justify-items:center;gap:4px;min-height:53px;background:var(--po-wash);border:1px solid transparent;border-radius:5px}.px-minis svg{width:16px;height:16px;color:var(--dot)}.px-minis b{font-size:17px}.px-minis span{font-size:11px}
.px-minis button[aria-pressed=true]{border-color:#82aef0;background:color-mix(in srgb,#3675e6 10%,var(--pc-paper))}.px-subhead{margin:9px 0 2px}.px-line{display:flex;align-items:center;gap:6px;width:100%;min-width:0;min-height:28px;border:0;border-bottom:1px solid var(--pc-edge);background:transparent;font-size:12px;text-align:left}.px-line:last-child{border-bottom:0}.px-line span{flex:1;min-width:0;text-overflow:ellipsis;white-space:nowrap;overflow:hidden}.px-line b{font-weight:600;white-space:nowrap}
.px-risk-symbol{width:15px;height:15px;flex:none;color:var(--dot)}.px-line>i{width:7px;height:7px;border-radius:50%;background:var(--dot)}.px-stack{display:flex;height:7px;border-radius:4px;overflow:hidden;margin:8px 0}.px-stack>i{background:var(--dot);display:block}.px-box>strong{font-size:24px}.px-box strong small{margin-left:3px;font-size:12px}
.px-box{--dot:#3273df}.px-box :nth-child(5n+2){--dot:#8061cb}.px-box :nth-child(5n+3){--dot:#258e9b}.px-box :nth-child(5n+4){--dot:#be8334}.px-box :nth-child(5n+5){--dot:#2a927b}.px-org{display:flex;align-items:center;gap:12px;margin-bottom:8px}.px-org b{display:block;font-size:13px}.px-ring{display:grid;place-items:center;width:57px;height:57px;border-radius:50%;background:conic-gradient(#3d81e4 var(--pct),var(--po-rule) 0)}.px-ring strong{display:grid;place-content:center;display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:50%;background:var(--pc-paper);font-size:13px}
</style>