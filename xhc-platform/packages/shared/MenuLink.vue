<script setup lang="ts">
import {ref,onMounted,watch} from 'vue'
import {useRoute} from 'vue-router'
import {api} from './api'
const route=useRoute(),entry=ref<{name:string;linkUrl:string}>(),error=ref(''),busy=ref(false)
async function load(){entry.value=undefined;error.value='';try{entry.value=await api('/navigation/resolve?path='+encodeURIComponent(route.path))}catch(e){error.value=(e as Error).message}}
async function open(){
 const popup=window.open('about:blank','_blank');if(popup)popup.opener=null
 busy.value=true;error.value=''
 try{const current=await api<{linkUrl:string}>('/navigation/resolve?path='+encodeURIComponent(route.path));const url=current.linkUrl.startsWith('/')?import.meta.env.BASE_URL.replace(/\/$/,'')+current.linkUrl:current.linkUrl;if(popup)popup.location.replace(url);else error.value='浏览器阻止了新窗口，请允许此站点打开窗口后重试。'}catch(e){popup?.close();error.value=(e as Error).message}finally{busy.value=false}
}
onMounted(load);watch(()=>route.path,load)
</script>
<template><section class="link-entry"><span class="link-symbol">↗</span><h1>{{entry?.name||'网页入口'}}</h1><p v-if="error" role="alert">{{error}}</p><template v-else-if="entry"><p>在新窗口打开此工作入口。外部系统使用自己的登录与访问权限。</p><button :disabled="busy" data-audit="navigate" @click="open">{{busy?'正在校验访问权限…':'打开网页 ↗'}}</button></template><p v-else>正在加载入口…</p></section></template>
<style scoped>.link-entry{max-width:760px;margin:32px auto;padding:48px 28px;background:#fff;border:1px solid #e3e9f2;border-radius:12px;text-align:center;color:#344b6b}.link-symbol{display:grid;place-items:center;margin:0 auto 22px;width:54px;height:54px;border-radius:12px;background:#edf2ff;color:#526fce;font-size:28px}.link-entry small{letter-spacing:2px;color:#8c9cb7;font-size:10px}.link-entry h1{font-size:24px;margin:18px 0}.link-entry p{font-size:13px;line-height:1.9;color:#7b8fae}.link-entry button{border:0;background:#526fce;color:#fff;border-radius:6px;padding:12px 25px;margin-top:20px;cursor:pointer;font:inherit}.link-entry button:disabled{opacity:.6}</style>
