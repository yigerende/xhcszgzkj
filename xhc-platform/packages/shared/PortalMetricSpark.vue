<script setup lang="ts">
import {computed} from 'vue'

const props=defineProps<{values?:Array<number|null>;label:string}>()
const graph=computed(()=>{
 const samples=props.values||[]
 const known=samples.filter((n):n is number=>n!=null&&Number.isFinite(n))
 const low=Math.min(...known), high=Math.max(...known)
 const dots:{x:number;y:number}[]=[]
 const segments:string[]=[]
 let last:{x:number;y:number}|undefined
 samples.forEach((value,index)=>{
  if(value==null||!Number.isFinite(value)){last=undefined;return}
  const x=3+index*66/Math.max(1,samples.length-1)
  const y=high===low?13:23-20*(value-low)/(high-low)
  if(last){
   const middle=(last.x+x)/2
   segments.push(`M${last.x},${last.y} C${middle},${last.y} ${middle},${y} ${x},${y}`)
  }
  dots.push({x,y});last={x,y}
 })
 return {dots,path:segments.join(' '),last:dots.at(-1)}
})
</script>
<template>
 <svg class="pc-metric-spark" viewBox="0 0 72 26" role="img" :aria-label="label+(graph.dots.length?'，有 '+graph.dots.length+' 期数据':'，暂无历史数据')">
  <title>{{label}}{{graph.dots.length?'':' · 暂无历史数据'}}</title>
  <template v-if="graph.dots.length">
   <path :d="graph.path" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
   <circle v-for="(dot,i) in graph.dots" :key="i" :cx="dot.x" :cy="dot.y" :r="dot===graph.last?2:1" fill="currentColor"/>
  </template>
  <path v-else d="M4 16H68" stroke="currentColor" opacity=".35" stroke-dasharray="2 4"/>
 </svg>
</template>
