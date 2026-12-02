<script setup lang="ts">
import {computed,ref} from 'vue'
import regions from './assets/portal-desktop/china-regions.json'
const props=defineProps<{points:{label:string;value:number}[];page:number;pages:number}>()
const selected=ref('')
// Boundaries: DataV 100000_full. Prefecture names: modood/Administrative-divisions-of-China.
const names=new Map<string,string>()
for(const region of regions){
 if(!region.name)continue
 names.set(region.name.replace(/(壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区|省|市)$/,''),region.name)
 for(const city of region.cities)names.set(city.replace(/市$/,''),region.name)
}
const totals=computed(()=>{
 const counts=new Map<string,number>();let unmatched=0
 for(const point of props.points){
  const place=String(point.label||'').trim()
  const province=names.get(place)||names.get(place.replace(/[省市]$/,''))||[...names].find(([prefix])=>place.startsWith(prefix))?.[1]
  if(province)counts.set(province,(counts.get(province)||0)+Number(point.value))
  else unmatched+=Number(point.value)
 }
 return {counts,unmatched,high:Math.max(1,...counts.values())}
})
function color(name:string){
 const value=totals.value.counts.get(name)
 return value?'hsl(215 80% '+(82-40*Math.sqrt(value/totals.value.high))+'%)':'#e0eafa'
}
</script>
<template><div class="market-map"><svg viewBox="0 0 335 305" role="img" aria-label="客户区域分布"><path v-for="region in regions" :key="region.name" :d="region.path" :fill="color(region.name)" stroke="white" stroke-width=".5" @pointerenter="selected=region.name" @pointerleave="selected=''"><title>{{region.name}} {{totals.counts.get(region.name)||0}} 家</title></path></svg><small>{{selected?selected+' · '+(totals.counts.get(selected)||0)+' 家':'未识别地区 '+totals.unmatched+' 家'}}<template v-if="pages>1"> · 第 {{page}} / {{pages}} 页</template></small></div></template>
<style scoped>.market-map{position:relative;flex:1;min-height:150px;display:grid;place-items:center}.market-map svg{width:100%;height:175px;display:block}.market-map small{color:#617594;padding:4px 8px;font-size:11px}.market-map path:hover{fill:#306cf4}</style>
