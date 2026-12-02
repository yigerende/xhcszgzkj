<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue'
import {showToast} from 'vant'
import {useRouter} from 'vue-router'
import {api,ApiError} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import Icon from '../../../../packages/shared/Icon.vue'
import type {ApplicationEntry} from '../../../../packages/shared/application-catalog'
const props=defineProps<{appId:string;items:ApplicationEntry[];search?:string}>()
const emit=defineEmits<{navigate:[]}>()
const auth=useAuth(),router=useRouter()
const favorites=ref<string[]>([]),version=ref(0),ready=ref(false),saving=ref(false),error=ref('')
const selected=ref<ApplicationEntry>(),expanded=ref<string[]>([])
const key=computed(()=>'list:desk-functions:'+props.appId)
let generation=0
async function read(){
 const n=++generation;ready.value=false;error.value='';favorites.value=[];selected.value=undefined
 try{const result=await api('/preferences?'+new URLSearchParams({key:key.value}))
  if(n===generation){favorites.value=result.value.favorites||[];version.value=result.version;ready.value=true}
 }catch(e){if(n===generation)error.value=(e as Error).message}
}
watch([key,()=>auth.user?.username],read,{immediate:true})
const visible=computed(()=>props.items.filter(item=>[item.name,item.category,item.description].join(' ').toLocaleLowerCase().includes((props.search||'').trim().toLocaleLowerCase())))
const groups=computed(()=>{
 const byId=new Map(visible.value.map(item=>[item.id,item]))
 const all=new Map<string,ApplicationEntry[]>()
 for(const item of visible.value){const name=item.category||'业务功能';if(!all.has(name))all.set(name,[]);all.get(name)!.push(item)}
 return [{name:'常用',favorite:true,items:favorites.value.flatMap(id=>byId.has(id)?[byId.get(id)!]:[])},...[...all].map(([name,items])=>({name,items,favorite:false}))]
})
const tones=['#2177df','#25845f','#7651ca','#c86720','#087f9f','#455fcb','#b04b69']
function tone(item:ApplicationEntry){
 let value=0;for(const char of item.id)value=(value*31+char.charCodeAt(0))>>>0
 return tones[value%tones.length]
}
function clearReleaseGuard(){
 window.removeEventListener('click',swallowRelease,true)
 window.removeEventListener('pointerdown',clearReleaseGuard,true)
 window.removeEventListener('keydown',clearReleaseGuard,true)
}
function swallowRelease(event:MouseEvent){event.preventDefault();event.stopImmediatePropagation();clearReleaseGuard()}
function showAction(item:ApplicationEntry){
 if(saving.value||!ready.value)return
 // A held finger can release over the newly opened overlay. Consume only that gesture.
 clearReleaseGuard();window.addEventListener('click',swallowRelease,true)
 window.addEventListener('pointerdown',clearReleaseGuard,true);window.addEventListener('keydown',clearReleaseGuard,true)
 selected.value=item
}
let timer:ReturnType<typeof setTimeout>|undefined,startX=0,startY=0,suppressed=''
function cancelHold(){clearTimeout(timer);timer=undefined}
function press(e:PointerEvent,item:ApplicationEntry){
 cancelHold();suppressed=''
 if(!e.isPrimary||e.button!==0)return
 startX=e.clientX;startY=e.clientY
 timer=setTimeout(()=>{suppressed=item.id;showAction(item)},480)
}
function move(e:PointerEvent){if(Math.hypot(e.clientX-startX,e.clientY-startY)>8)cancelHold()}
function tap(item:ApplicationEntry){if(suppressed===item.id){suppressed='';return}if(selected.value)return;emit('navigate');void router.push(item.path)}
function context(item:ApplicationEntry){cancelHold();suppressed=item.id;showAction(item)}
function expand(name:string){expanded.value=expanded.value.includes(name)?expanded.value.filter(g=>g!==name):[...expanded.value,name]}
const actionLabel=computed(()=>selected.value&&favorites.value.includes(selected.value.id)?'移出常用':'添加到常用')
async function commit(){
 const item=selected.value;if(!item||saving.value||!props.items.some(i=>i.id===item.id))return
 const n=generation,k=key.value,add=!favorites.value.includes(item.id);saving.value=true;error.value=''
 try{
  for(let attempt=0;attempt<2;attempt++){
   const next=favorites.value.filter(id=>id!==item.id&&props.items.some(i=>i.id===id))
   if(add)next.unshift(item.id)
   if(next.length>50){showToast('常用已满，请先移出一个功能');return}
   try{const result=await api('/preferences',{method:'PUT',body:JSON.stringify({key:k,version:version.value,value:{favorites:next}})})
    if(n===generation){favorites.value=result.value.favorites;version.value=result.version;selected.value=undefined;showToast(add?'已添加到常用':'已移出常用')}return
   }catch(e){
    if(!(e instanceof ApiError)||e.status!==409||attempt)throw e
    const fresh=await api('/preferences?'+new URLSearchParams({key:k}));if(n!==generation)return
    favorites.value=fresh.value.favorites||[];version.value=fresh.version
   }
  }
 }catch(e){if(n===generation)error.value=(e as Error).message}
 finally{saving.value=false}
}
onBeforeUnmount(()=>{cancelHold();clearReleaseGuard();generation++})
</script>
<template><div class="function-directory" @scroll.capture="cancelHold"><section v-for="g in groups" :key="(g.favorite?'p:':'c:')+g.name" :aria-label="g.name"><header><h3>{{g.name}}</h3><button v-if="!g.favorite&&!search&&g.items.length>8" type="button" :aria-expanded="expanded.includes(g.name)" @click="expand(g.name)">{{expanded.includes(g.name)?'收起':'显示全部（'+g.items.length+'）'}}<Icon name="chevronRight"/></button></header><p v-if="g.favorite&&!g.items.length" class="pin-empty">{{search?'没有匹配的常用功能':'长按下方功能，添加到常用'}}</p><div v-else class="function-tiles"><button v-for="item in g.favorite||search||expanded.includes(g.name)?g.items:g.items.slice(0,8)" :key="item.id" type="button" :aria-label="item.name" aria-haspopup="dialog" @pointerdown="press($event,item)" @pointermove="move" @pointerup="cancelHold" @pointercancel="cancelHold" @pointerleave="cancelHold" @contextmenu.prevent="context(item)" @keydown.shift.f10.prevent="context(item)" @click="tap(item)"><span class="function-symbol" :style="{'--tile-color':tone(item)}"><Icon :name="item.icon||'grid'"/></span><span class="tile-label">{{item.name}}</span></button></div></section><van-empty v-if="!visible.length" image-size="60" :description="search?'没有匹配的功能':'暂无已授权功能'"/><p v-if="error&&!selected" role="alert">{{error}} <button @click="read">重试</button></p><van-popup teleport="body" :show="!!selected" position="bottom" round safe-area-inset-bottom role="dialog" aria-label="常用功能设置" :close-on-click-overlay="!saving" @update:show="v=>{if(!v&&!saving)selected=undefined}"><div v-if="selected" class="pin-actions"><h3>{{selected.name}}</h3><button :disabled="saving" type="button" @click="commit">{{actionLabel}}</button><p v-if="error" role="alert">{{error}}</p><button :disabled="saving" type="button" @click="selected=undefined">取消</button></div></van-popup></div></template>
<style scoped>.function-directory{color:var(--text,#182839);user-select:none;-webkit-touch-callout:none}.function-directory section+section{margin-top:25px}.function-directory header{display:flex;justify-content:space-between;align-items:center;min-height:38px}.function-directory h3,.pin-actions h3{font-size:16px;font-weight:650;margin:0}.function-directory header button{border:0;background:none;color:var(--primary,#3875cd);min-height:44px;font:inherit;font-size:12px;display:flex;align-items:center;gap:3px}.function-directory header .icon{width:14px;height:14px;transform:rotate(90deg)}.function-directory header button[aria-expanded=true] .icon{transform:rotate(-90deg)}.function-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px 4px;padding-top:8px}.function-tiles button{min-width:0;min-height:79px;padding:2px 0 4px;display:flex;align-items:center;flex-direction:column;gap:7px;font:inherit;border:0;background:none;color:inherit;touch-action:pan-y;cursor:pointer}.function-symbol{height:clamp(42px,12vw,51px);aspect-ratio:1;display:grid;place-items:center;background:linear-gradient(145deg,color-mix(in srgb,var(--tile-color),white 17%),var(--tile-color) 75%);border-radius:24%;box-shadow:inset 0 0 0 1px #ffffff35;color:#fff}.function-symbol .icon{width:56%;height:56%;stroke-width:1.85}.tile-label{font-size:13px;line-height:1.4;overflow-wrap:anywhere;text-align:center;max-width:100%}.function-tiles button:active .function-symbol{filter:brightness(.9)}.function-tiles button:focus-visible{outline:2px solid var(--primary,#3778da);border-radius:9px}.pin-empty{margin:6px 0 0;font-size:13px;color:var(--muted,#64768e);padding:13px 0}.pin-actions{padding:20px 16px 12px;color:var(--text,#22364c);background:var(--surface,#fff)}.pin-actions h3{margin:0 0 12px}.pin-actions button{display:block;width:100%;min-height:48px;font:inherit;border:0;border-radius:10px;margin:6px 0;color:var(--primary,#3375d5);background:var(--soft,#f2f5fa)}.pin-actions button:last-child{color:var(--muted,#657891)}</style>
