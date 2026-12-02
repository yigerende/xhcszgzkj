<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref,watch} from 'vue'
type Sample = {label:string;x:number;values:{y:number;color:string;text:string}[]}
const props=defineProps<{samples:Sample[];left:number;right:number;top:number;bottom:number;title:string}>()
const root=ref<SVGGElement>()
const index=ref(0),inspecting=ref(false),visible=ref(false),reduced=ref(true)
const sample=computed(()=>props.samples[index.value])
const tipWidth=computed(()=>Math.min(176,(props.right-props.left)*.52))
const tipX=computed(()=>Math.max(props.left,Math.min(props.right-tipWidth.value,(sample.value?.x||0)+7)))
let timer:ReturnType<typeof setTimeout>|undefined,observer:IntersectionObserver|undefined
const motion=matchMedia('(prefers-reduced-motion: reduce)')
function stop(){clearTimeout(timer)}
function advance(){
  stop()
  if(!visible.value||reduced.value||document.hidden||inspecting.value||index.value>=props.samples.length-1)return
  timer=setTimeout(()=>{index.value++;advance()},1800)
}
function reset(){index.value=Math.max(0,props.samples.length-3);inspecting.value=false;advance()}
function preference(){reduced.value=motion.matches;advance()}
watch(()=>props.samples,reset,{immediate:true})
watch(visible,advance)
onMounted(()=>{
  preference()
  motion.addEventListener('change',preference)
  document.addEventListener('visibilitychange',advance)
  observer=new IntersectionObserver(entries=>{visible.value=entries[0]?.isIntersecting===true})
  if(root.value?.ownerSVGElement)observer.observe(root.value.ownerSVGElement)
})
onBeforeUnmount(()=>{stop();observer?.disconnect();motion.removeEventListener('change',preference);document.removeEventListener('visibilitychange',advance)})
function leave(){if(!root.value?.contains(document.activeElement))release()}
function inspect(){stop();inspecting.value=true}
function release(){inspecting.value=false;index.value=Math.max(0,props.samples.length-1)}
function point(e:PointerEvent){
  const matrix=root.value?.getScreenCTM()
  if(!matrix||!props.samples.length)return
  const x=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse()).x
  inspect()
  index.value=props.samples.reduce((best,p,i)=>Math.abs(p.x-x)<Math.abs(props.samples[best].x-x)?i:best,0)
}
function key(e:KeyboardEvent){
  const last=props.samples.length-1
  const destinations:Record<string,number>={ArrowLeft:index.value-1,ArrowRight:index.value+1,Home:0,End:last}
  if(e.key==='Escape'){release();return}
  if(!(e.key in destinations))return
  e.preventDefault();inspect();index.value=Math.max(0,Math.min(last,destinations[e.key]))
}
</script>
<template>
 <g ref="root" class="portal-trend-cursor" @pointermove="point" @pointerdown="point"
    @pointerleave="leave" @focusin="inspect" @focusout="release" @keydown="key">
   <rect :x="left" :y="top" :width="right-left" :height="bottom-top" fill="transparent" tabindex="0" role="slider"
     :aria-label="title+'，按日期查看'" :aria-valuemin="1" :aria-valuemax="samples.length" :aria-valuenow="index+1"
     :aria-valuetext="sample?[sample.label,...sample.values.map(v=>v.text)].join('，'):''"/>
   <g v-if="sample&&(inspecting||(!reduced&&visible))" pointer-events="none">
     <line :x1="sample.x" :x2="sample.x" :y1="top" :y2="bottom" stroke="currentColor" stroke-opacity=".3" stroke-dasharray="3 4"/>
     <circle v-for="v in sample.values" :key="v.text" :cx="sample.x" :cy="v.y" r="4" :fill="v.color" stroke="white" stroke-width="1.6"/>
     <foreignObject v-if="inspecting" :x="tipX" :y="top" :width="tipWidth" :height="bottom-top">
       <div class="portal-trend-tip"><b>{{sample.label}}</b><span v-for="v in sample.values" :key="v.text">{{v.text}}</span></div>
     </foreignObject>
   </g>
 </g>
</template>
<style scoped>
.portal-trend-cursor{color:var(--po-muted,#677487);cursor:crosshair;touch-action:pan-y}
.portal-trend-tip{width:max-content;max-width:100%;box-sizing:border-box;background:var(--po-paper,#fff);border:1px solid var(--po-rule,#dce2e9);color:var(--po-ink,#24354a);border-radius:5px;padding:4px 6px;font:11px/1.35 system-ui}
.portal-trend-tip :is(b,span){display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
</style>
