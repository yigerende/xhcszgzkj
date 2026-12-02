<script setup lang="ts">
import {computed,nextTick,onBeforeUnmount,onMounted,ref,shallowRef,watch} from 'vue'
import Icon from './Icon.vue'

type Item={id:string;title:string}
import {closableTabs,type TabCloseMode} from './workspace-page'
const props=defineProps<{tabs:Item[];active:string;home:string}>()
const emit=defineEmits<{select:[id:string];close:[id:string,mode:TabCloseMode]}>()
const host=ref<HTMLElement>(),strip=ref<HTMLElement>(),more=ref<HTMLButtonElement>(),popup=ref<HTMLElement>()
const folded=shallowRef(new Set<string>())
const overflow=computed(()=>props.tabs.filter(t=>folded.value.has(t.id)))
const menu=ref<'overflow'|'actions'>()
const anchor=ref(''),left=ref(0),top=ref(0)
let observer:ResizeObserver|undefined
function fit(){
 if(!host.value||!strip.value||!more.value)return
 const nodes=Array.from(strip.value.children) as HTMLElement[]
 const gap=parseFloat(getComputedStyle(strip.value).columnGap)||0
 const width=host.value.getBoundingClientRect().width
 const items=nodes.map(el=>({id:el.dataset.id!,width:el.getBoundingClientRect().width}))
 let total=items.reduce((sum,i)=>sum+i.width,0)+Math.max(0,items.length-1)*gap
 const next=new Set<string>()
 if(total>width){
  const budget=width-more.value.getBoundingClientRect().width-gap
  for(let i=items.length-1;i>=0&&total>budget;i--){
   const tab=items[i]!
   if(tab.id===props.active)continue
   next.add(tab.id)
   total-=tab.width+gap
  }
 }
 if(next.size!==folded.value.size||[...next].some(id=>!folded.value.has(id)))folded.value=next
 if(menu.value==='overflow'&&!next.size)dismiss()
}
function watchSizes(){
 observer?.disconnect()
 if(!host.value||!strip.value||!more.value)return
 observer?.observe(host.value);observer?.observe(more.value)
 for(const el of strip.value.children)observer?.observe(el)
 fit()
}
watch(()=>props.tabs.map(t=>t.id),watchSizes,{flush:'post'})
watch(()=>props.active,()=>{dismiss();fit()},{flush:'post'})
function focusAnchor(){
 const id=folded.value.has(anchor.value)?props.active:anchor.value
 const button=Array.from(strip.value?.querySelectorAll<HTMLElement>('[role=tab]')||[]).find(el=>el.dataset.page===id)
 const target=button||strip.value?.querySelector<HTMLElement>('[aria-selected=true]')
 target?.focus({preventScroll:true})
}
function dismiss(restore=false){
 const previous=menu.value
 menu.value=undefined
 if(restore&&previous){
  if(previous==='overflow'&&overflow.value.length)more.value?.focus()
  else focusAnchor()
 }
}
async function show(kind:'overflow'|'actions',id:string,x:number,y:number,alignEnd=false){
 menu.value=kind;anchor.value=id;left.value=x;top.value=y
 await nextTick()
 if(!popup.value||menu.value!==kind)return
 const box=popup.value.getBoundingClientRect()
 left.value=Math.max(6,Math.min(alignEnd?x-box.width:x,document.documentElement.clientWidth-box.width-6))
 top.value=Math.max(6,Math.min(y,window.innerHeight-box.height-6))
 popup.value.querySelector<HTMLElement>('button:enabled')?.focus({preventScroll:true})
}
function showMore(){
 if(menu.value==='overflow'){dismiss(true);return}
 const box=more.value!.getBoundingClientRect()
 void show('overflow',props.active,box.right,box.bottom+4,true)
}
function context(e:MouseEvent,id:string){
 e.preventDefault();e.stopPropagation()
 void show('actions',id,e.clientX,e.clientY)
}
function select(id:string){dismiss();emit('select',id)}
function close(id:string,mode:TabCloseMode){dismiss(true);emit('close',id,mode)}
const actionLabels=[
 {mode:'current',label:'关闭当前页签'},
 {mode:'others',label:'关闭其他页签'},
 {mode:'right',label:'关闭右侧页签'},
 {mode:'left',label:'关闭左侧页签'},
 {mode:'all',label:'关闭全部页签'}
] as const
const actions=computed(()=>actionLabels.map(action=>({
 ...action,enabled:closableTabs(props.tabs,props.home,anchor.value,action.mode).length>0
})))
function keyboardContext(e:KeyboardEvent,id:string){
 e.preventDefault()
 const box=(e.currentTarget as HTMLElement).getBoundingClientRect()
 void show('actions',id,box.left,box.bottom)
}
function tabKeys(e:KeyboardEvent,tab:Item){
 if(e.key==='ContextMenu'||(e.key==='F10'&&e.shiftKey)){
  keyboardContext(e,tab.id);return
 }
 const i=props.tabs.findIndex(t=>t.id===tab.id),n=props.tabs.length
 const move:Record<string,number>={ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}
 if(e.key==='Delete'){e.preventDefault();close(tab.id,'current');return}
 if(move[e.key]!==undefined){e.preventDefault();select(props.tabs[move[e.key]!]!.id)}
}
function menuKeys(e:KeyboardEvent){
 if(e.key==='Escape'){e.preventDefault();dismiss(true);return}
 if(e.key==='Tab'){dismiss(true);return}
 const items=Array.from(popup.value?.querySelectorAll<HTMLButtonElement>('button:enabled')||[])
 if(!items.length)return
 const i=items.indexOf(document.activeElement as HTMLButtonElement),n=items.length
 const move:Record<string,number>={ArrowDown:(i+1)%n,ArrowUp:(i+n-1)%n,Home:0,End:n-1}
 if(move[e.key]!==undefined){e.preventDefault();items[move[e.key]!]!.focus()}
}
function outside(e:PointerEvent){
 if(!popup.value?.contains(e.target as Node)&&!more.value?.contains(e.target as Node))dismiss()
}
function resize(){dismiss()}
onMounted(()=>{
 observer=new ResizeObserver(fit);watchSizes()
 document.addEventListener('pointerdown',outside);window.addEventListener('resize',resize)
})
onBeforeUnmount(()=>{
 observer?.disconnect();document.removeEventListener('pointerdown',outside);window.removeEventListener('resize',resize)
})
function focusActive(){strip.value?.querySelector<HTMLElement>('[aria-selected=true]')?.focus({preventScroll:true})}
defineExpose({focusActive})
</script>
<template>
 <nav class="workspace-tabs" aria-label="已打开页面" @contextmenu="context($event,active)">
  <div ref="host" class="ws-tab-bar">
   <div ref="strip" class="workspace-tab-strip" role="tablist" aria-label="业务页面">
    <div v-for="t in tabs" :key="t.id" :data-id="t.id" class="workspace-tab" :class="{selected:active===t.id,parked:folded.has(t.id)}" :inert="folded.has(t.id)" @contextmenu="context($event,t.id)">
     <button type="button" role="tab" :data-page="t.id" :title="t.title" :aria-selected="active===t.id" :tabindex="active===t.id?0:-1" @click="select(t.id)" @keydown="tabKeys($event,t)">
      <Icon v-if="t.id===home" name="home"/><span>{{t.title}}</span>
     </button>
     <button v-if="t.id!==home" type="button" class="workspace-tab-close" :aria-label="'关闭'+t.title" @click="close(t.id,'current')">×</button>
    </div>
   </div>
   <button ref="more" class="ws-tab-more" :class="{parked:!overflow.length}" :inert="!overflow.length" aria-label="更多页签" title="更多页签" aria-haspopup="menu" :aria-expanded="menu==='overflow'" @click="showMore" @keydown.down.prevent="showMore">更多<Icon name="chevronDown"/></button>
  </div>
  <Teleport to="body">
   <div v-if="menu" ref="popup" class="ws-tab-menu" :style="{left:left+'px',top:top+'px'}" role="menu" :aria-label="menu==='actions'?'页签操作':'更多页签'" tabindex="-1" @keydown="menuKeys">
    <template v-if="menu==='overflow'"><button v-for="t in overflow" :key="t.id" type="button" role="menuitem" :title="t.title" @click="select(t.id)" @contextmenu="context($event,t.id)" @keydown.shift.f10.prevent="keyboardContext($event,t.id)">{{t.title}}</button></template>
    <template v-else><button v-for="action in actions" :key="action.mode" type="button" role="menuitem" :disabled="!action.enabled" @click="close(anchor,action.mode)">{{action.label}}</button></template>
   </div>
  </Teleport>
 </nav>
</template>
<style scoped>
.workspace-tabs{min-width:0;max-width:100%;padding:0 12px;box-sizing:border-box;background:var(--xhc-surface,#fff);border-bottom:1px solid var(--xhc-border,#e1e7ef);color:var(--xhc-text,#485a70)}
.ws-tab-bar{display:flex;align-items:stretch;gap:3px;container-type:inline-size;position:relative;min-width:0}
.workspace-tab-strip{display:flex;align-items:stretch;gap:3px;flex:1;min-width:0;overflow:hidden;min-height:34px}
.workspace-tab{display:flex;align-items:center;flex:none;position:relative;border-inline-end:1px solid var(--xhc-border,#e6ebf2)}
.parked{position:absolute!important;inset-inline-start:0;top:0;visibility:hidden;pointer-events:none}
.workspace-tab.selected{background:var(--sys-selected,#eaf2ff);color:var(--sys-primary,#2563d9)}
.workspace-tab.selected::after{content:"";position:absolute;inset:auto 3px 0;height:2px;background:currentColor}
.workspace-tab button,.ws-tab-more{display:inline-flex;align-items:center;gap:6px;align-self:stretch;border:0;background:transparent;color:inherit;font:inherit;font-size:12px;padding:0 10px;cursor:pointer;white-space:nowrap}
.workspace-tab [role=tab]>span{display:block;max-width:min(24ch,max(1ch,calc(100cqi - 134px)));overflow:hidden;text-overflow:ellipsis}
.workspace-tab button:focus-visible,.ws-tab-more:focus-visible{outline:2px solid currentColor;outline-offset:-3px}
.workspace-tab .workspace-tab-close{padding:0 6px;font-size:15px;opacity:.7}
.workspace-tab button:hover,.ws-tab-more:hover{background:color-mix(in srgb,currentColor 8%,transparent)}
.ws-tab-more{flex:none;gap:4px;border-inline-start:1px solid var(--xhc-border,#e1e7ef)}
.workspace-tab .icon,.ws-tab-more .icon{width:14px;height:14px}
.ws-tab-menu{position:fixed;z-index:3100;display:grid;min-width:148px;max-width:min(300px,calc(100vw - 12px));max-height:min(380px,calc(100dvh - 16px));overflow:auto;box-sizing:border-box;padding:4px;border:1px solid var(--xhc-border,#e1e7ef);border-radius:8px;background:var(--sys-surface,var(--xhc-surface,#fff));box-shadow:0 6px 24px #162a4728;color:var(--sys-ink,var(--xhc-text,#344560))}
.ws-tab-menu button{border:0;border-radius:4px;background:transparent;color:inherit;text-align:start;font:inherit;font-size:13px;line-height:1.5;padding:7px 10px;cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ws-tab-menu button:is(:hover,:focus-visible):enabled{outline:none;background:var(--sys-selected,#eaf2ff);color:var(--sys-primary,#2563d9)}
.ws-tab-menu button:disabled{opacity:.45;cursor:default}
@media(max-width:700px){.workspace-tabs{padding:0 6px}.workspace-tab-strip{min-height:38px}.workspace-tab .workspace-tab-close{min-width:28px}.ws-tab-menu button{min-height:40px}}
</style>
