<script setup lang="ts">
import {ref,watch} from 'vue'
import {pendingNavigation} from './access'
const props=defineProps<{local?:boolean}>()
const visible=ref(false)
watch(pendingNavigation,(target,previous,onCleanup)=>{
 if(!target){visible.value=false;return}
 if(!props.local||visible.value){visible.value=true;return}
 const timer=setTimeout(()=>{visible.value=true},220)
 onCleanup(()=>clearTimeout(timer))
},{immediate:true})
</script>
<template><div v-if="visible" class="navigation-pending" :class="{'navigation-local':local}" role="status" aria-live="polite"><i/><span>正在打开页面…</span></div></template>
<style scoped>.navigation-pending{position:fixed;inset:0 0 auto;z-index:3000;height:3px;overflow:clip;pointer-events:none;background:#e8effc}.navigation-pending i{display:block;width:35%;height:100%;background:#3774d8;animation:navigation-progress 1s ease-in-out infinite}.navigation-pending span{position:fixed;right:24px;top:76px;padding:8px 14px;border:1px solid #dae5f6;border-radius:7px;background:#fff;color:#4e6b94;font-size:12px;box-shadow:0 4px 18px #24477712}.navigation-local{position:absolute;inset:0 0 auto var(--module-nav-width,0px);z-index:2;height:2px}.navigation-local span{position:absolute;inset:0 auto auto 0;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);padding:0;border:0}@keyframes navigation-progress{from{transform:translateX(-100%)}to{transform:translateX(385%)}}@media(prefers-reduced-motion:reduce){.navigation-pending i{animation:none;width:100%}}</style>
