<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue'

const props=defineProps<{target?:HTMLElement|null;label:string}>()
const rail=ref<HTMLElement>(),thumb=ref<HTMLElement>(),limit=ref(0),offset=ref(0),width=ref(0),viewport=ref(0),content=ref(0),dragging=ref(false)
const thumbWidth=computed(()=>Math.min(width.value,Math.max(40,content.value?width.value*viewport.value/content.value:0)))
const travel=computed(()=>Math.max(0,width.value-thumbWidth.value))
const thumbLeft=computed(()=>limit.value?offset.value/limit.value*travel.value:0)
let target:HTMLElement|undefined,observer:ResizeObserver|undefined,frame=0,grab=0,start=0,pointer:number|undefined
function measure(){frame=0;if(!target)return;viewport.value=target.clientWidth;content.value=target.scrollWidth;limit.value=Math.max(0,content.value-viewport.value);width.value=rail.value?.clientWidth||viewport.value;offset.value=Math.min(limit.value,Math.max(0,target.scrollLeft))}
function schedule(){if(!frame)frame=requestAnimationFrame(measure)}
function disconnect(){target?.removeEventListener('scroll',schedule);observer?.disconnect();if(frame)cancelAnimationFrame(frame);frame=0}
watch(()=>props.target,element=>{disconnect();target=element||undefined;if(!target)return;target.addEventListener('scroll',schedule,{passive:true});observer=new ResizeObserver(schedule);observer.observe(target);if(target.firstElementChild)observer.observe(target.firstElementChild);if(rail.value)observer.observe(rail.value);schedule()},{immediate:true,flush:'post'})
function moveTo(left:number){if(target){target.scrollLeft=Math.max(0,Math.min(limit.value,left));offset.value=target.scrollLeft}}
function point(event:PointerEvent){if(travel.value)moveTo((event.clientX-start-grab)/travel.value*limit.value)}
function down(event:PointerEvent){if(event.button!==0||!limit.value||!rail.value)return;event.preventDefault();start=rail.value.getBoundingClientRect().left;grab=thumb.value?.contains(event.target as Node)?event.clientX-thumb.value.getBoundingClientRect().left:thumbWidth.value/2;pointer=event.pointerId;dragging.value=true;rail.value.focus({preventScroll:true});rail.value.setPointerCapture(pointer);point(event)}
function move(event:PointerEvent){if(pointer===event.pointerId)point(event)}
function up(event:PointerEvent){if(pointer!==event.pointerId)return;if(rail.value?.hasPointerCapture(event.pointerId))rail.value.releasePointerCapture(event.pointerId);pointer=undefined;dragging.value=false}
function key(event:KeyboardEvent){const value=event.key==='Home'?0:event.key==='End'?limit.value:event.key==='ArrowLeft'?offset.value-48:event.key==='ArrowRight'?offset.value+48:event.key==='PageUp'?offset.value-viewport.value*.8:event.key==='PageDown'?offset.value+viewport.value*.8:null;if(value!==null){event.preventDefault();moveTo(value)}}
onBeforeUnmount(disconnect)
</script>

<template><div ref="rail" v-show="limit>1" class="horizontal-scrollbar" :class="{dragging}" role="scrollbar" tabindex="0" :aria-label="label" aria-orientation="horizontal" :aria-valuemin="0" :aria-valuemax="Math.round(limit)" :aria-valuenow="Math.round(offset)" :aria-valuetext="Math.round(limit?offset/limit*100:0)+'%'" @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="up" @lostpointercapture="up" @keydown="key"><span class="horizontal-scroll-track"/><span ref="thumb" class="horizontal-scroll-thumb" :style="{width:thumbWidth+'px',transform:'translate3d('+thumbLeft+'px,0,0)'}"><i/></span></div></template>

<style scoped>
.horizontal-scrollbar{position:relative;display:block;box-sizing:border-box;width:100%;height:24px;outline:none;touch-action:none;user-select:none;cursor:pointer}
.horizontal-scroll-track{position:absolute;left:0;right:0;top:9px;height:6px;border-radius:999px;background:var(--portal-soft-surface,#edf2f9);box-shadow:inset 0 0 0 1px var(--fs-border,#e1e8f3)}
.horizontal-scroll-thumb{position:absolute;inset:0 auto 0 0;min-width:0;cursor:grab;will-change:transform;display:flex;align-items:center}
.horizontal-scroll-thumb:before{content:'';width:100%;height:6px;border-radius:999px;background:#a9bcd9;transition:background-color .15s,height .15s}
.horizontal-scroll-thumb i{position:absolute;left:50%;width:14px;height:3px;transform:translateX(-50%);border-inline:1px solid #f5f8fd;background:linear-gradient(90deg,transparent 46%,#f5f8fd 46%,#f5f8fd 54%,transparent 54%);opacity:.9}
.horizontal-scrollbar:hover .horizontal-scroll-thumb:before,.horizontal-scrollbar:focus-visible .horizontal-scroll-thumb:before,.dragging .horizontal-scroll-thumb:before{height:8px;background:var(--fs-accent,#6f8fc7)}
.horizontal-scrollbar:focus-visible{border-radius:6px;outline:2px solid var(--fs-accent,#4263eb);outline-offset:1px}
.dragging .horizontal-scroll-thumb{cursor:grabbing}
@media(pointer:coarse){.horizontal-scrollbar{height:28px}.horizontal-scroll-track{top:11px}}
@media(prefers-reduced-motion:reduce){.horizontal-scroll-thumb:before{transition:none}}
@media print{.horizontal-scrollbar{display:none!important}}
</style>
