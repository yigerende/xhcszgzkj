<script setup lang="ts">
import {ref,computed,watch,onMounted,onBeforeUnmount,nextTick,useId} from 'vue'
import {api} from './api'
import {useAuth} from './auth'
import Icon from './Icon.vue'
import PageBar from './PageBar.vue'
interface Option {id:string;name:string;category_name:string;is_default:boolean;icon?:string;description?:string;featured?:boolean}
const props=defineProps<{modelValue:string;name?:string;disabled?:boolean;compact?:boolean}>()
const emit=defineEmits<{'update:modelValue':[string];change:[]}>()
const auth=useAuth(),host=ref<HTMLElement>(),trigger=ref<HTMLButtonElement>(),search=ref<HTMLInputElement>(),opened=ref(false),q=ref(''),items=ref<Option[]>([]),page=ref(1),pageSize=ref(10),total=ref(0),availableTotal=ref(0),busy=ref(false),error=ref(''),panelId=useId()+'-portals'
const label=computed(()=>props.compact?'切换':props.modelValue?(props.name||'当前门户'):(props.name||'默认门户'))
let controller:AbortController|undefined,sequence=0,timer:ReturnType<typeof setTimeout>|undefined
async function load(){
 clearTimeout(timer);controller?.abort();controller=new AbortController();const n=++sequence;busy.value=true;error.value='';items.value=[]
 try{const r=await api<{items:Option[];total:number}>('/portal/options?'+new URLSearchParams({page:String(page.value),pageSize:String(pageSize.value),q:q.value.trim()}),{signal:controller.signal});if(n!==sequence)return;items.value=r.items;total.value=r.total;if(!q.value.trim())availableTotal.value=r.total;if(page.value>Math.max(1,Math.ceil(r.total/pageSize.value))){page.value=1;void load()}}
 catch(e){if(n===sequence&&!controller.signal.aborted)error.value=(e as Error).message}
 finally{if(n===sequence)busy.value=false}
}
async function toggle(){if(props.disabled)return;opened.value=!opened.value;if(opened.value){void load();await nextTick();search.value?.focus()}}
function close(focus=false){opened.value=false;if(focus)trigger.value?.focus()}
function choose(id:string){if(busy.value||props.disabled)return;emit('update:modelValue',id);emit('change');close(true)}
function filter(){page.value=1;controller?.abort();sequence++;items.value=[];busy.value=true;clearTimeout(timer);timer=setTimeout(load,180)}
function outside(e:PointerEvent){if(host.value&&!host.value.contains(e.target as Node))close()}
function keydown(e:KeyboardEvent){if(e.key==='Escape'&&opened.value){e.preventDefault();close(true)}}
watch(()=>auth.user?.username,()=>{close();q.value='';page.value=1;total.value=0;availableTotal.value=0;void load()})
onMounted(()=>{void load();document.addEventListener('pointerdown',outside);document.addEventListener('keydown',keydown)})
onBeforeUnmount(()=>{sequence++;controller?.abort();clearTimeout(timer);document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',keydown)})
</script>
<template><div ref="host" class="portal-switcher" v-if="availableTotal>1||modelValue||error||opened">
 <span class="portal-switcher-label">切换门户</span><button ref="trigger" class="portal-switcher-trigger" aria-label="切换门户" :aria-expanded="opened" :aria-controls="panelId" aria-haspopup="dialog" :disabled="disabled" @click="toggle"><Icon v-if="!compact" name="monitor"/><span>{{label}}</span><Icon name="chevronDown"/></button><span class="portal-switcher-hint">按权限切换工作空间</span>
 <div v-if="opened" :id="panelId" class="portal-switcher-panel" role="dialog" aria-label="选择工作门户" :aria-busy="busy">
  <header><b>选择工作门户</b><button aria-label="关闭门户选择" @click="close(true)"><Icon name="close"/></button></header>
  <form class="portal-switcher-search" @submit.prevent="page=1;load()"><Icon name="search"/><input ref="search" v-model="q" type="search" maxlength="100" aria-label="搜索门户名称" placeholder="搜索门户名称，如 CEO、研发…" @input="filter"><button type="submit" aria-label="搜索门户">搜索</button></form>
  <p v-if="error" class="portal-switcher-error">{{error}} <button @click="load">重试</button></p>
  <div class="portal-switcher-options"><p v-if="busy" class="portal-switcher-status">正在查找可用门户…</p><template v-else><button v-if="!q" class="portal-switcher-option" :class="{active:!modelValue}" @click="choose('')"><span class="portal-option-icon"><Icon name="home"/></span><span><b>{{items.find(p=>p.is_default)?.name||(!modelValue?name:'')||'默认门户'}}</b><small>默认首页</small></span><Icon v-if="!modelValue" name="check"/></button><button v-for="item in items.filter(p=>q||!p.is_default)" :key="item.id" class="portal-switcher-option" :class="{active:modelValue===item.id}" @click="choose(item.is_default?'':item.id)"><span class="portal-option-icon"><Icon :name="item.icon||'monitor'"/></span><span><b>{{item.name}}<em v-if="item.featured">常用</em></b><small>{{item.description||item.category_name}}</small></span><Icon v-if="modelValue===item.id" name="check"/></button><p v-if="!items.length&&!error" class="portal-switcher-status">没有匹配的可用门户</p></template></div>
  <PageBar v-model:page="page" v-model:pageSize="pageSize" :total="total" :busy="busy" @change="load"/>
 </div>
</div></template>
<style scoped>
.portal-switcher{position:relative;display:flex;align-items:center;gap:12px;margin:18px 0 14px;z-index:20;flex-wrap:wrap}.portal-switcher-label{font-size:12px;color:#5c7293}.portal-switcher-trigger{display:flex;align-items:center;gap:9px;border:1px solid #d6e2f4;background:white;padding:9px 12px;border-radius:7px;color:#466b9f;font:inherit;font-size:12px;cursor:pointer;max-width:calc(100vw - 125px)}.portal-switcher-trigger span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.portal-switcher-trigger>.icon{width:15px;height:15px;flex-shrink:0}.portal-switcher-hint{color:#96a7be;font-size:11px}.portal-switcher-panel{position:absolute;top:calc(100% + 8px);left:55px;width:min(390px,calc(100vw - 40px));box-sizing:border-box;background:white;border:1px solid #dce5f1;border-radius:12px;box-shadow:0 12px 40px #20395522;padding:15px;z-index:25}.portal-switcher-panel header{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}.portal-switcher-panel header b{font-size:13px;color:#355174}.portal-switcher-panel header button{border:0;background:transparent;color:#91a1b6;cursor:pointer;padding:4px}.portal-switcher-panel header .icon{width:15px;height:15px}.portal-switcher-search{display:flex;align-items:center;gap:7px;padding:8px 10px;background:#f6f8fc;border:1px solid #e1e8f3;border-radius:7px}.portal-switcher-search>.icon{width:15px;height:15px;color:#8097b7}.portal-switcher-search input{width:0;flex:1;min-width:0;outline:0;border:0;background:transparent;font:inherit;font-size:12px;color:#385576}.portal-switcher-search button,.portal-switcher-error button{background:none;border:0;color:#4e72ae;font-size:11px;cursor:pointer}.portal-switcher-options{max-height:min(420px,50vh);overflow-y:auto;overscroll-behavior:contain;margin:9px -5px 0;padding:0 5px}.portal-switcher-option{display:flex;align-items:center;gap:11px;width:100%;padding:10px;border:0;background:white;border-radius:7px;text-align:left;color:#445d7e;font:inherit;cursor:pointer}.portal-switcher-option:hover,.portal-switcher-option.active{background:#eff4fd;color:#3464bc}.portal-option-icon{display:grid;place-items:center;width:30px;height:30px;border-radius:7px;background:#f2f6fc;flex:none}.portal-option-icon .icon{width:16px;height:16px}.portal-switcher-option b{display:block;font-weight:500;font-size:12px}.portal-switcher-option small{display:block;margin-top:4px;color:#95a4b8;font-size:10px}.portal-switcher-option>.icon{width:15px;height:15px;margin-left:auto}.portal-switcher-error,.portal-switcher-status{font-size:12px;line-height:1.8;padding:12px;color:#8b9bb2}.portal-switcher-error{color:#b87070}.portal-switcher-panel :deep(.page-bar){padding-top:12px;border-top:1px solid #e9eef5;margin-top:8px;gap:8px;font-size:10px;justify-content:space-between}.portal-switcher-panel :deep(.page-bar select){max-width:100px}.portal-switcher-panel :deep(.page-bar button){height:27px;min-width:27px;padding:0 7px}.portal-switcher button:focus-visible{outline:2px solid #7197dc;outline-offset:2px}.portal-switcher-trigger:disabled{opacity:.6;cursor:wait}@media(max-width:600px){.portal-switcher-panel{left:0;width:min(390px,calc(100vw - 36px))}.portal-switcher-hint{display:none}}
.portal-switcher-option em{font-style:normal;font-size:9px;color:#718db7;background:#edf3fe;padding:2px 5px;margin-left:8px;border-radius:3px}
</style>
