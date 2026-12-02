<script setup lang="ts">
import {computed,nextTick,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import type {Menu} from './auth'
import Icon from './Icon.vue'
const props=defineProps<{menus:Menu[];active?:string;target:(id:string)=>string;choiceRoot?:string;choices?:Menu[];showChoices?:boolean;selected?:string}>()
const route=useRoute(),router=useRouter(),host=ref<HTMLElement>(),measure=ref<HTMLElement>(),shown=ref<string[]>([]),opened=ref(false)
const visible=computed(()=>props.menus.filter(m=>shown.value.includes(m.id)))
const overflow=computed(()=>props.menus.filter(m=>!shown.value.includes(m.id)))
function chooseMenu(menu:Menu){return menu.id===props.choiceRoot&&props.showChoices&&!!props.choices?.length}
function label(menu:Menu){
 return menu.id===props.choiceRoot&&!props.showChoices&&props.choices?.length===1?props.choices[0]!.name:menu.name
}
const overflowItems=computed(()=>overflow.value.flatMap(menu=>chooseMenu(menu)?props.choices||[]:[menu]))
let observer:ResizeObserver|undefined,frame=0
function layout(){
 const width=host.value?.clientWidth||0,items=[...measure.value?.querySelectorAll<HTMLElement>('[data-measure]')||[]]
 if(!width||items.length!==props.menus.length)return
 const gap=20,widths=items.map(e=>Math.ceil(e.getBoundingClientRect().width)),all=widths.reduce((a,b)=>a+b,0)+Math.max(0,widths.length-1)*gap
 if(all<=width){shown.value=props.menus.map(m=>m.id);return}
 const budget=Math.max(0,width-100-gap),indices:number[]=[];let used=0
 for(let i=0;i<widths.length;i++){const cost=widths[i]!+(indices.length?gap:0);if(used+cost>budget)break;indices.push(i);used+=cost}
 const active=props.menus.findIndex(m=>m.id===props.active)
 if(active>=0&&!indices.includes(active)){
  while(indices.length&&used+gap+widths[active]!>budget){const last=indices.pop()!;used-=widths[last]!+(indices.length?gap:0)}
  if(widths[active]!<=budget)indices.push(active)
 }
 shown.value=indices.map(i=>props.menus[i]!.id)
}
function schedule(){cancelAnimationFrame(frame);frame=requestAnimationFrame(layout)}
function go(id:string){opened.value=false;void router.push(props.target(id))}
watch(()=>[props.menus,props.active],async()=>{await nextTick();schedule()},{deep:true})
watch(()=>route.fullPath,()=>opened.value=false)
onMounted(()=>{observer=new ResizeObserver(schedule);if(host.value)observer.observe(host.value);if(measure.value)observer.observe(measure.value);schedule();void document.fonts.ready.then(schedule)})
onBeforeUnmount(()=>{observer?.disconnect();cancelAnimationFrame(frame)})
</script>
<template><nav ref="host" class="ep-top-nav top-modules" aria-label="顶部模块">
 <template v-for="menu in visible" :key="menu.id">
 <el-dropdown v-if="chooseMenu(menu)" trigger="click" placement="bottom-start" @command="go">
  <button type="button" class="top-choice" :class="{active:active===menu.id}" aria-haspopup="menu">{{menu.name}}<Icon name="chevronDown"/></button>
  <template #dropdown><el-dropdown-menu class="top-applications" :aria-label="menu.name">
   <el-dropdown-item v-for="entry in choices" :key="entry.id" :command="entry.id" :class="{'is-current':entry.id===selected}"><Icon :name="entry.icon||'monitor'"/><span>{{entry.name}}</span><Icon v-if="entry.id===selected" name="check"/></el-dropdown-item>
  </el-dropdown-menu></template>
 </el-dropdown>
 <router-link v-else :to="target(menu.id)" :class="{active:active===menu.id}" :aria-current="active===menu.id?'page':undefined">{{label(menu)}}<small v-if="menu.id==='menu:assistant'">AI</small></router-link></template>
 <el-dropdown v-if="overflow.length" trigger="click" placement="bottom-end" @command="go" @visible-change="opened=$event">
  <button class="top-more" aria-label="更多应用" aria-haspopup="menu" :aria-expanded="opened" :class="{active:overflow.some(m=>m.id===active)}"><Icon name="grid"/><span>{{overflow.find(m=>m.id===active)?.name||'更多应用'}}</span><Icon name="chevronDown"/></button>
  <template #dropdown><el-dropdown-menu class="top-applications"><el-dropdown-item v-for="menu in overflowItems" :key="menu.id" :command="menu.id" :class="{'is-current':menu.id===active}"><Icon :name="menu.icon||'grid'"/><span>{{menu.name}}</span><small v-if="menu.id===active">当前</small></el-dropdown-item></el-dropdown-menu></template>
 </el-dropdown>
 <div ref="measure" class="top-measure" aria-hidden="true" inert data-audit-ignore><span v-for="menu in menus" :key="menu.id" data-measure :class="{active:active===menu.id}">{{label(menu)}}<Icon v-if="chooseMenu(menu)" name="chevronDown"/><small v-if="menu.id==='menu:assistant'">AI</small></span></div>
</nav></template>
<style scoped>
.ep-portal .ep-top-nav.top-modules{position:relative;flex:1 1 0;min-width:0;overflow:visible;gap:20px;justify-content:flex-start;margin-left:8px;scrollbar-width:none}.top-modules::-webkit-scrollbar{display:none}.top-modules>a{flex-shrink:0}.top-modules :deep(.el-dropdown){height:100%;flex-shrink:0;display:flex;align-items:center;margin-left:0}.top-more{display:flex;align-items:center;gap:7px;border:1px solid transparent;border-radius:7px;padding:9px 10px;background:transparent;color:#64738b;font:inherit;font-size:12px;white-space:nowrap;cursor:pointer;max-width:170px}.top-more:hover,.top-more.active{color:#315ed4;background:#f1f5fc;border-color:#e0e8f7}.top-more:focus-visible{outline:2px solid #6686df;outline-offset:2px}.top-more span{max-width:100px;overflow:hidden;text-overflow:ellipsis}.top-more .icon{width:14px;height:14px}.top-measure{position:absolute;visibility:hidden;pointer-events:none;left:0;top:0;display:flex;gap:20px;width:max-content;height:0;overflow:hidden}.top-measure>span{display:flex;gap:6px;align-items:center;font-size:14px;white-space:nowrap}.top-measure .active{font-weight:600}.top-applications{min-width:225px;max-height:min(520px,70vh);overflow-y:auto;padding:8px!important}.top-applications :deep(.el-dropdown-menu__item){gap:12px;min-height:43px;border-radius:6px;color:#435570}.top-applications .icon{width:18px;height:18px;color:#8298bc}.top-applications small{margin-left:auto;font-size:10px;color:#587bd1}.top-applications :deep(.is-current){background:#edf3ff;color:#315ed4}@media(max-width:1100px){.top-measure>span{font-size:13px}}@media(max-width:800px){.ep-portal .ep-top-nav.top-modules{flex:1 1 100%;margin-left:0}.top-measure>span{font-size:12px}}@media(max-width:520px){.top-measure>span{font-size:11px}}
.top-choice{position:relative;display:flex;align-items:center;align-self:stretch;gap:5px;font:inherit;font-size:14px;color:var(--sys-muted,#58647a);cursor:pointer;border:0;background:none;padding:0;white-space:nowrap}
.top-choice>.icon,.top-measure .icon{width:12px;height:12px}
.top-choice.active,.top-choice:hover{color:var(--primary)}
.top-choice.active{font-weight:600}
.top-choice.active::after{content:'';position:absolute;bottom:0;inset-inline:0;height:3px;border-radius:2px;background:currentColor}
@media(max-width:1100px){.top-choice{font-size:13px}}
@media(max-width:800px){.top-choice{font-size:12px}}
@media(max-width:520px){.top-choice{font-size:11px}}
</style>
