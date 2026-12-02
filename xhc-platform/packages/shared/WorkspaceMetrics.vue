<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import Icon from './Icon.vue'
import {metricRowSizes} from './metric-layout'
import type {WorkspaceAppearance,WorkspaceTone} from './model-api'
interface Metric {id:string;label:string;unit?:string;icon?:string;description?:string;tone?:WorkspaceTone;status:string;value?:number|null;note?:string}
const props=defineProps<{items:Metric[];appearance?:WorkspaceAppearance;mobile?:boolean}>()
const element=ref<HTMLElement>(),width=ref(0)
let observer:ResizeObserver|undefined
watch(element,el=>{observer?.disconnect();if(el){width.value=el.clientWidth;observer=new ResizeObserver(entries=>{width.value=entries[0]?.contentRect.width||0});observer.observe(el)}})
onBeforeUnmount(()=>observer?.disconnect())
const rows=computed(()=>{let offset=0;return metricRowSizes(props.items.length,props.mobile?props.appearance?.mobileMetricRows??2:props.appearance?.metricRows??1,width.value,props.mobile?10:18).map(size=>{const row=props.items.slice(offset,offset+size);offset+=size;return row})})
</script>
<template><section v-if="items.length&&appearance?.metricsVisible!==false" ref="element" class="mw-metrics" aria-label="台账统计"><div v-for="(row,i) in rows" :key="i" class="mw-metric-row" :style="{'--metric-columns':row.length}"><article v-for="m in row" :key="m.id" :data-tone="m.tone||appearance?.accent||'blue'"><div class="mw-metric-label"><span>{{m.label}}</span><i :data-tone="m.tone||appearance?.accent||'blue'"><Icon :name="m.icon||'chart'"/></i></div><strong>{{m.status==='LOADING'?'…':m.status==='READY'?Number(m.value).toLocaleString('zh-CN',{maximumFractionDigits:2}):m.status==='WAITING_SOURCE'?'待接入':m.status==='RESTRICTED'?'受限':'—'}}<small v-if="m.status==='READY'">{{m.unit}}</small></strong><p>{{m.description||m.note}}</p></article></div></section></template>
