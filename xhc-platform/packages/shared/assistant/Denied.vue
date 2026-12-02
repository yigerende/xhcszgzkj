<script setup lang="ts">
import {useAuth} from '../auth'
import {useRouter} from 'vue-router'
import {clientUrl} from './urls'
defineProps<{mobile:boolean}>()
const auth=useAuth(),router=useRouter()
</script>
<template><div class="client-denied"><h1>暂时无法打开此工作空间</h1><p>请确认账号具有助手菜单及使用权限，或联系管理员。</p><div class="row"><button class="btn primary" @click="router.replace('/assistant')">重新检查权限</button><a v-if="clientUrl(mobile?'mobile':'portal')" class="btn" :href="clientUrl(mobile?'mobile':'portal')">返回企业系统</a><button class="btn" @click="auth.logout()">退出登录</button></div></div></template>
<style scoped>.client-denied{padding:10vh 6vw;max-width:800px;margin:auto}.client-denied h1{font-size:23px}.client-denied p{color:#8493a8}.row{flex-wrap:wrap}</style>
