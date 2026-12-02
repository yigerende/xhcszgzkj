<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {api} from './api'
import type {PortalPreview} from './portal-preview'
const props=defineProps<{data:PortalPreview;motion?:string}>()
const emit=defineEmits<{close:[]}>()
const modal=ref<HTMLDialogElement>()
const fields=computed(()=>props.data.fields.filter(f=>f.value!==null&&f.value!==undefined&&f.value!==''))
onMounted(()=>modal.value?.showModal())
type NoticeBlock={type:string;text?:string}
const article=ref<NoticeBlock[]>([]),articleError=ref('')
watch(()=>props.data.noticeId,async (id,_,cleanup)=>{
 article.value=[];articleError.value=''
 if(!id)return
 const controller=new AbortController()
 cleanup(()=>controller.abort())
 try{
  const notice=await api<{content:NoticeBlock[]}>('/notices/'+encodeURIComponent(id),{signal:controller.signal})
  if(!controller.signal.aborted)article.value=notice.content.filter(block=>block.text)
 }catch(e){if(!controller.signal.aborted)articleError.value=(e as Error).message}
},{immediate:true})
function close(){modal.value?.close()}
function open(){
 const action=props.data.open
 close()
 void action()
}
function backdrop(e:MouseEvent){
 if(e.target!==modal.value)return
 const box=modal.value!.getBoundingClientRect()
 if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)close()
}
</script>
<template>
 <Teleport to="body"><dialog ref="modal" class="portal-data-preview" :data-portal-motion="motion" aria-labelledby="portal-data-caption" @close="emit('close')" @click="backdrop">
  <header><div><small>{{data.section}}</small><h2 id="portal-data-caption">{{data.title}}</h2></div><button type="button" aria-label="关闭预览" autofocus @click="close">×</button></header>
  <dl v-if="fields.length"><template v-for="(f,i) in fields" :key="i"><dt>{{f.label}}</dt><dd>{{f.value}}</dd></template></dl>
  <section v-if="article.length" class="article-copy"><p v-for="(block,i) in article" :key="i" :class="{'article-bullet':block.type==='bullet'}">{{block.text}}</p></section>
  <p v-if="articleError" class="article-copy" role="alert">{{articleError}}</p>
  <footer><button type="button" @click="open">{{data.action||'进入业务页面'}} →</button></footer>
 </dialog></Teleport>
</template>
<style scoped>
.portal-data-preview{box-sizing:border-box;width:min(490px,calc(100vw - 28px));max-height:80dvh;overflow:auto;padding:0;border:1px solid var(--sys-line,#dce5f1);border-radius:14px;background:var(--sys-surface,#fff);color:var(--sys-ink,#22354d);box-shadow:0 14px 70px #15273935}
.portal-data-preview::backdrop{background:#10233d50}
header,footer{display:flex;align-items:flex-start;justify-content:space-between;padding:18px 22px}
header{border-bottom:1px solid var(--sys-line,#e3e9f1);gap:12px}
small,dt{font-size:12px;color:var(--sys-muted,#627389)}
h2{font-size:19px;line-height:1.45;margin:4px 0 0;overflow-wrap:anywhere}
button{font:inherit;cursor:pointer;border:0;border-radius:6px}
header button{font-size:22px;color:inherit;background:transparent}
dl{margin:14px 22px;display:grid;grid-template-columns:minmax(72px,auto) minmax(0,1fr);gap:0 16px;font-size:14px}
dt,dd{padding:8px 0;margin:0;overflow-wrap:anywhere;white-space:pre-wrap}
.article-copy{margin:14px 22px;line-height:1.8;font-size:14px}
.article-copy p{margin:8px 0}.article-bullet{display:list-item;margin-left:1.2em!important}
footer{justify-content:flex-end}
footer button{padding:8px 14px;background:#2863df;color:white;font-size:13px}
</style>
