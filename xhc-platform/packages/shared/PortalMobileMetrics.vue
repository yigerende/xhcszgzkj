<script setup lang="ts">
import {RouterLink} from 'vue-router'
defineProps<{metrics:any[];sourcePath?:(metric:any)=>string|null|undefined}>()
const states:Record<string,string>={CONNECTED:'当前授权范围',EMPTY:'暂无记录',PARTIAL:'部分字段缺失',PENDING:'待接入',DENIED:'数据权限受限',INVALID:'待重新绑定',LOADING:'读取中',PREVIEW:'布局预览',UNATTRIBUTED:'暂不能分摊',UNAVAILABLE:'暂不可计算'}
function display(m:any){
 if(m.value===null||m.value===undefined)return {text:'—',unit:m.unit}
 const n=Number(m.value),scale=m.unit==='元'?(Math.abs(n)>=1e8?1e8:Math.abs(n)>=1e4?1e4:1):1
 return {text:(n/scale).toLocaleString('zh-CN',{maximumFractionDigits:scale>1?2:m.precision??0}),unit:scale===1e8?'亿元':scale===1e4?'万元':m.unit}
}
</script>
<template><div class="pwm-metrics" :class="{'pwm-three':metrics.length===3}"><component :is="sourcePath?.(m)?RouterLink:'article'" v-for="m in metrics" :key="m.id" :to="sourcePath?.(m)" class="pwm-metric"><div class="pwm-label"><span>{{m.label}}</span><span v-if="sourcePath?.(m)" class="pwm-source-arrow" aria-hidden="true">↗</span></div><strong>{{display(m).text}}<small>{{display(m).unit}}</small></strong><span class="pwm-state">{{states[m.status]||'当前授权范围'}}</span></component></div></template>
<style scoped>
.pwm-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0;padding:16px 0 8px}.pwm-metrics .pwm-metric{min-width:0;padding:0 18px 12px;position:relative;text-decoration:none}.pwm-metrics .pwm-metric:nth-child(even){border-left:1px solid var(--line,#e3eaf3)}.pwm-metrics .pwm-metric:nth-child(n+3){padding-top:16px}.pwm-label{display:flex;align-items:start;gap:4px;min-height:20px;font-size:12px;line-height:1.5;color:var(--muted,#667b96)}.pwm-label>span{flex:1;overflow-wrap:anywhere}.pwm-label>.pwm-source-arrow{flex:none;color:var(--primary,#3376ed);text-decoration:none;min-width:28px;min-height:20px;text-align:right}.pwm-metrics strong{display:block;color:var(--text,#1f344f);font-size:32px;font-weight:650;letter-spacing:-1px;line-height:1.2;margin-top:8px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.pwm-metrics strong small{font-size:11px;font-weight:400;letter-spacing:0;margin-left:5px;color:var(--muted,#667b96)}.pwm-state{display:block;font-size:10px;color:var(--muted,#71829a);line-height:1.5;margin-top:8px}.pwm-three{grid-template-columns:repeat(3,minmax(0,1fr))}.pwm-three .pwm-metric{padding:0 12px 8px}.pwm-three .pwm-metric+.pwm-metric{border-left:1px solid var(--line,#e3eaf3)}.pwm-three strong{font-size:27px}.pwm-metric:focus-visible{outline:2px solid var(--primary,#3376ed);outline-offset:2px;border-radius:5px}
</style>
