<script setup lang="ts">
import {computed,onMounted} from 'vue'
import {useAuth} from '../auth'
import {clientUrl} from './urls'
const props=defineProps<{mobile?:boolean}>(),auth=useAuth()
const url=computed(()=>clientUrl(props.mobile?'assistant-mobile':'assistant'))
// This component is mounted only after the portal's live navigation authorization.
onMounted(()=>{if(auth.canPath('/assistant')&&auth.can('agent:read')&&url.value)location.replace(url.value)})
</script>
<template><section class="assistant-launch"><h1>芯华超助手</h1><p>{{url?'正在打开独立工作空间…':'请管理员配置独立助手访问地址。'}}</p><a v-if="url&&auth.canPath('/assistant')&&auth.can('agent:read')" :href="url">打开助手工作空间</a><p v-else-if="url">当前账号没有助手访问权限。</p></section></template>
<style scoped>.assistant-launch{padding:50px 25px;text-align:center;color:#536b90}.assistant-launch h1{font-size:24px}.assistant-launch a{display:inline-block;padding:12px 24px;background:#2d61df;color:white;border-radius:10px;text-decoration:none}</style>
