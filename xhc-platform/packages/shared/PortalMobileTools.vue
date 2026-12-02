<script setup lang="ts">
import {nextTick,onBeforeUnmount,onMounted,ref,watch} from 'vue'
import Icon from './Icon.vue'
const props=defineProps<{pages:{id:string;title:string}[];modelValue:string;period?:string;showPeriod?:boolean;expanded?:boolean}>()
const emit=defineEmits<{'update:modelValue':[value:string];'update:expanded':[value:boolean]}>()
const tabs=ref<HTMLElement>()
function revealActive(){
 const host=tabs.value,active=host?.querySelector<HTMLElement>('[aria-current=page]')
 if(!host||!active)return
 // Scroll only the tab strip; never move the page or delay the selected content.
 const h=host.getBoundingClientRect(),a=active.getBoundingClientRect()
 if(a.left<h.left)host.scrollLeft-=h.left-a.left+6
 else if(a.right>h.right)host.scrollLeft+=a.right-h.right+6
}
watch(()=>props.modelValue,async()=>{await nextTick();revealActive()})
let resizeObserver:ResizeObserver|undefined
onMounted(()=>{
 if(tabs.value){resizeObserver=new ResizeObserver(revealActive);resizeObserver.observe(tabs.value)}
})
onBeforeUnmount(()=>resizeObserver?.disconnect())
</script>
<template><section v-if="pages.length>1||showPeriod" class="portal-mobile-tools">
 <div class="pmt-row">
  <nav v-if="pages.length>1" ref="tabs" class="pmt-tabs" aria-label="门户页签"><button v-for="p in pages" :key="p.id" :aria-current="modelValue===p.id?'page':undefined" :class="{active:modelValue===p.id}" @click="emit('update:modelValue',p.id)">{{p.title}}</button></nav>
  <button v-if="showPeriod" class="pmt-period" :aria-expanded="!!expanded" aria-label="选择统计期间" @click="emit('update:expanded',!expanded)"><Icon name="calendar"/><span>{{period==='week'?'本周':period==='month'?'本月':period==='quarter'?'本季':period==='custom'?'自选':'本年'}}</span><Icon name="chevronDown" class="pmt-chevron"/></button>
 </div>
 <div v-if="showPeriod&&expanded" class="pmt-panel"><slot/></div>
</section></template>
<style scoped>
.portal-mobile-tools{min-width:0;margin:0 0 15px}.pmt-row{display:flex;align-items:center;gap:5px;padding:5px;background:#fff;border:1px solid #e3e9f2;border-radius:11px;min-height:54px}.pmt-tabs{display:flex;align-items:stretch;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none;overscroll-behavior-x:contain;gap:4px}.pmt-tabs::-webkit-scrollbar{display:none}.pmt-tabs button{position:relative;flex:none;min-height:44px;padding:9px 12px;background:transparent;border:1px solid transparent;border-radius:7px;color:#62718a;white-space:nowrap;font:inherit;font-size:13px;line-height:1.4;cursor:pointer}.pmt-tabs button.active{color:#255ec4;font-weight:600;background:#edf4ff;border-color:#d9e6fc}@media(hover:hover){.pmt-tabs button:not(.active):hover{background:#f3f6fb;color:#2d568e}}.pmt-period{flex:none;display:flex;align-items:center;gap:5px;min-height:44px;padding:0 7px 0 10px;border:0;border-left:1px solid #e3e9f2;background:transparent;font:inherit;font-size:12px;color:#627a9a;cursor:pointer;margin-left:auto}.pmt-period>.icon{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.7}.pmt-period>.pmt-chevron{width:12px;height:12px}.pmt-period[aria-expanded=true]{color:#2f64b5}.pmt-period[aria-expanded=true]>.pmt-chevron{transform:rotate(180deg)}.pmt-panel{margin-top:10px;padding:12px;background:#fff;border:1px solid #e0e7f1;border-radius:11px}.pmt-panel :deep(.ed-controls){display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0!important;padding:0!important;border:0!important;width:100%;background:transparent!important}.pmt-panel :deep(.ed-period){display:flex;width:100%;border:1px solid #e0e7f1;border-radius:7px;overflow:hidden}.pmt-panel :deep(.ed-period button){flex:1;min-height:40px;background:white;border:0;color:#617899;font:inherit;font-size:12px;padding:7px!important}.pmt-panel :deep(.ed-period button.active){background:#eaf1fd;color:#2b60b1}.pmt-panel :deep(.ed-dates){display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);width:100%;gap:8px;align-items:center;font-size:11px;color:#7a8ca4}.pmt-panel :deep(.ed-dates input){box-sizing:border-box;min-width:0;width:100%;min-height:40px;padding:6px 5px!important;background:white;border:1px solid #dce5f1;border-radius:7px;font:inherit;font-size:12px;color:#4e688d}.pmt-panel :deep(.ed-dates button){grid-column:1/-1;min-height:40px;background:#edf3fd;border:0;border-radius:7px;font:inherit;font-size:12px;color:#315f9c}.pmt-panel :deep(.ed-scope){display:none}.pmt-panel :deep(.pd-error){margin:10px 0 0;padding:10px;font-size:12px}.pmt-tabs button:focus-visible,.pmt-period:focus-visible{outline:2px solid #668ada;outline-offset:-3px}
</style>
