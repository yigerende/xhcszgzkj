<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import {reportDocumentActivity} from './activity'

/** Only application-owned HTML documents belong here, never user-supplied HTML. */
const props=defineProps<{html:string;title:string;links?:Record<string,string>}>()
const frame=ref<HTMLIFrameElement>()
const previousTitle=document.title
const source=computed(()=>{
  const doc=new DOMParser().parseFromString(props.html,'text/html')
  for(const link of doc.querySelectorAll<HTMLAnchorElement>('a[href]')){
    const url=props.links?.[link.getAttribute('href')||'']
    if(url){link.href=new URL(url,location.origin).href;link.target='_blank';link.rel='noopener noreferrer'}
  }
  const bridge=doc.createElement('script')
  bridge.textContent=`document.addEventListener('click',function(event){
    const el=event.target instanceof Element?event.target.closest('a,button,[role="tab"]'):null;
    if(!el)return;
    const href=el.getAttribute('href');
    if(href&&href.startsWith('#')){
      const section=document.getElementById(href.slice(1));
      if(section){event.preventDefault();section.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});}
    }
    const control=el.matches('.print')?'preview':el.matches('[role="tab"]')?'tab':el.tagName==='A'?'link':'button';
    parent.postMessage({type:'xhc-guide-activity',control:control},'*');
  },true);`
  doc.body.append(bridge)
  return '<!doctype html>'+doc.documentElement.outerHTML
})
function receive(event:MessageEvent){
  if(event.source!==frame.value?.contentWindow||event.origin!=='null'||event.data?.type!=='xhc-guide-activity')return
  const control=event.data.control
  if(control==='link'||control==='button'||control==='tab'||control==='preview')reportDocumentActivity(control)
}
onMounted(()=>{document.title=props.title;window.addEventListener('message',receive)})
onBeforeUnmount(()=>{document.title=previousTitle;window.removeEventListener('message',receive)})
</script>
<template><iframe ref="frame" class="html-guide" :title="title" :srcdoc="source" sandbox="allow-scripts allow-modals allow-popups allow-popups-to-escape-sandbox allow-downloads" referrerpolicy="no-referrer"/></template>
<style scoped>.html-guide{display:block;width:100%;height:100dvh;border:0;background:#f4f7fb}</style>
