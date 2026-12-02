<script setup lang="ts">
import {ref,watch,onMounted,onBeforeUnmount} from 'vue'
import {useRouter,onBeforeRouteLeave,onBeforeRouteUpdate} from 'vue-router'
import {api} from './api'
import {embeddedModelPage} from './model-page-frame'
const props=defineProps<{model:string;view:string;name:string;mobile?:boolean;confirm:(text:string)=>Promise<boolean>}>(),router=useRouter()
const frame=ref<HTMLIFrameElement>()
const url=ref(''),standalone=ref(''),mode=ref(''),busy=ref(true),error=ref('')
let sequence=0,controller:AbortController|undefined
async function load(revalidate=false){
 controller?.abort();controller=new AbortController();const n=++sequence,signal=controller.signal
 if(!revalidate){url.value='';standalone.value='';busy.value=true}
 error.value=''
 if(embeddedModelPage){error.value='此页面不能继续嵌套其他页面，请从完整台账打开。';busy.value=false;return}
 try{
  const target=await api<{path:string;view:string;openMode:string}>('/models/'+encodeURIComponent(props.model)+'/workspaces/'+encodeURIComponent(props.view)+'/page',{signal})
  if(n!==sequence)return
  const query=target.view?{view:target.view}:{}
  standalone.value=router.resolve({path:target.path,query}).href;mode.value=target.openMode
  if(mode.value==='INLINE'){const next=router.resolve({path:target.path,query:{...query,modelPage:'1'}}).href;if(next!==url.value)busy.value=true;url.value=next}
  else {url.value='';busy.value=false}
 }catch(e){if(n===sequence&&(e as Error).name!=='AbortError'){url.value='';standalone.value='';error.value=(e as Error).message;busy.value=false}}
}
function refreshOnFocus(){if(document.visibilityState==='visible')void load(true)}
async function canLeave(){try{const event=new Event('beforeunload',{cancelable:true});if(frame.value?.contentWindow&&!frame.value.contentWindow.dispatchEvent(event))return props.confirm('页面中有未保存的内容，确认离开此页签？')}catch{}return true}
onBeforeRouteLeave(canLeave)
onBeforeRouteUpdate((to,from)=>to.fullPath!==from.fullPath?canLeave():true)
watch(()=>[props.model,props.view],()=>load(),{immediate:true})
onMounted(()=>{window.addEventListener('focus',refreshOnFocus);document.addEventListener('visibilitychange',refreshOnFocus)})
onBeforeUnmount(()=>{sequence++;controller?.abort();window.removeEventListener('focus',refreshOnFocus);document.removeEventListener('visibilitychange',refreshOnFocus)})
</script>
<template><section class="model-page-content" :class="{mobile}" :aria-busy="busy"><div v-if="error" class="model-page-message" role="alert"><b>暂时无法显示此页面</b><p>{{error}}</p><button @click="load()">重新加载</button></div><template v-else><div class="model-page-tools"><span>{{name}}</span><a v-if="standalone" :href="standalone" target="_blank" rel="noopener">新窗口打开 ↗</a></div><p v-if="busy" class="model-page-loading" role="status">正在加载页面…</p><iframe ref="frame" v-if="url" :key="url" :src="url" :title="name" @load="busy=false"/><div v-else-if="!busy" class="model-page-message"><b>{{name}}</b><p>在独立窗口中查看和操作此页面。</p><a :href="standalone" target="_blank" rel="noopener">打开页面 ↗</a></div></template></section></template>
<style scoped>
.model-page-content{position:relative;min-height:400px;background:#f8fafc}.model-page-tools{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 22px;background:#fff;border-bottom:1px solid #edf1f6;font-size:13px;color:#64748b}.model-page-content a{color:#316cd4;text-decoration:none;font-size:13px}.model-page-content iframe{display:block;width:100%;height:max(560px,calc(100dvh - 280px));border:0;background:#f8fafc}.model-page-message{padding:70px 24px;text-align:center;color:#6b7b91}.model-page-message b{font-size:17px;color:#263b57}.model-page-message p{margin:15px 0 24px}.model-page-message button,.model-page-message a{display:inline-block;border:1px solid #dae4f1;border-radius:8px;background:white;padding:10px 18px}.model-page-loading{position:absolute;z-index:1;top:60px;left:50%;transform:translateX(-50%);background:#fff;padding:12px 22px;border-radius:9px;box-shadow:0 4px 20px #213d5912;color:#6b7b91}.mobile iframe{height:max(520px,calc(100dvh - 220px))}.mobile .model-page-tools{padding:12px}
</style>
