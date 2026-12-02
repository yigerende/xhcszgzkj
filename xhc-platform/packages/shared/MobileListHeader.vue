<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import Icon from './Icon.vue'
const props=defineProps<{title:string;subtitle?:string;canCreate?:boolean;createLabel?:string;busy?:boolean;canExport?:boolean;exportBusy?:boolean}>()
const emit=defineEmits<{create:[];refresh:[];export:[]}>()
const menu=ref<HTMLDetailsElement>(),trigger=ref<HTMLElement>()
const label=computed(()=>props.createLabel||'新增记录')
const shortLabel=computed(()=>label.value.length<=4?label.value:'新增')
function close(focus=false){if(menu.value)menu.value.open=false;if(focus)trigger.value?.focus()}
function outside(event:PointerEvent){if(menu.value&&!menu.value.contains(event.target as Node))close()}
function escape(event:KeyboardEvent){if(event.key==='Escape'&&menu.value?.open){event.preventDefault();close(true)}}
function act(action:'refresh'|'export'){close(true);if(action==='refresh')emit('refresh');else emit('export')}
onMounted(()=>{document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape)})
onBeforeUnmount(()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)})
</script>
<template>
 <header class="mobile-list-header">
  <div class="mlh-title-row">
   <h1>{{title}}</h1>
   <div class="mlh-actions">
    <button v-if="canCreate" class="mlh-create" :aria-label="label" :title="label" @click="emit('create')"><Icon name="plus"/><span>{{shortLabel}}</span></button>
    <details ref="menu" class="mlh-more">
     <summary ref="trigger" aria-label="更多列表操作" title="更多列表操作"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg></summary>
     <div class="mlh-menu"><button :disabled="busy" @click="act('refresh')"><Icon name="refresh"/>{{busy?'正在刷新…':'刷新列表'}}</button><button v-if="canExport" :disabled="exportBusy" @click="act('export')"><Icon name="download"/>导出当前筛选</button></div>
    </details>
   </div>
  </div>
  <p v-if="subtitle">{{subtitle}}</p>
 </header>
</template>
<style scoped>
.mobile-list-header{margin:0 0 18px;padding:0;position:relative;z-index:2}.mlh-title-row{display:flex;align-items:center;gap:8px;min-height:48px}.mlh-title-row h1{flex:1;min-width:0;margin:0;font-size:22px;font-weight:650;line-height:1.4;letter-spacing:-.5px;color:#253e5e;overflow-wrap:anywhere}.mobile-list-header p{margin:5px 0 0;font-size:12px;line-height:1.7;color:#74859c;overflow-wrap:anywhere}.mlh-actions{display:flex;align-items:center;flex-shrink:0;gap:1px}.mlh-create{display:flex;align-items:center;justify-content:center;gap:4px;min-height:44px;padding:0 9px;border:0;border-radius:9px;background:transparent;color:#3268c6;font-size:14px!important;font-weight:600!important;white-space:nowrap}.mlh-create .icon{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8}.mlh-more{position:relative}.mlh-more summary{display:grid;place-items:center;width:44px;height:44px;list-style:none;cursor:pointer;color:#657b99;border-radius:9px}.mlh-more summary::-webkit-details-marker{display:none}.mlh-more summary svg{width:21px;height:21px;fill:currentColor}.mlh-more[open] summary,.mlh-create:active{background:#eaf0fa}.mlh-menu{position:absolute;right:0;top:48px;min-width:166px;padding:5px;background:#fff;border:1px solid #e2e8f1;border-radius:12px;box-shadow:0 8px 30px #203b6024}.mlh-menu button{display:flex;align-items:center;gap:10px;width:100%;min-height:46px;padding:0 12px;border:0;border-radius:7px;background:none;text-align:left;color:#3e5675;font-size:13px!important;white-space:nowrap}.mlh-menu button:hover{background:#f3f7fc}.mlh-menu .icon{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.7}.mlh-more summary:focus-visible{outline:2px solid #467deb;outline-offset:2px}
</style>
