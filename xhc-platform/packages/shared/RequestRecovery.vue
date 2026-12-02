<script setup lang="ts">
import {defineAsyncComponent} from 'vue'
import {exportContext} from './export-center'
const ExportCenter=defineAsyncComponent(()=>import('./ExportCenter.vue'))
import {ref,computed} from 'vue'
import {api,refreshCsrf,requestProblem} from './api'
import {useAuth} from './auth'
const auth=useAuth(),password=ref(''),busy=ref(false),error=ref('')
const session=computed(()=>requestProblem.value?.kind==='session'&&!!auth.user)
async function recover(){
 if(busy.value||!auth.user)return
 busy.value=true;error.value=''
 try{await refreshCsrf();await api('/auth/login',{method:'POST',body:new URLSearchParams({username:auth.user.username,password:password.value})});password.value='';await refreshCsrf();await auth.load();requestProblem.value=null}
 catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
</script>
<template><ExportCenter v-if="exportContext"/><Teleport to="body"><aside v-if="requestProblem&&auth.user" class="request-recovery" role="alert" aria-label="连接状态"><template v-if="session"><strong>重新验证身份</strong><p>登录已过期，当前页面与未保存输入已保留。</p><form @submit.prevent="recover"><label>{{auth.user.displayName}}<input v-model="password" required type="password" autocomplete="current-password" aria-label="登录密码" placeholder="输入密码继续"/></label><button type="submit" :disabled="busy">{{busy?'正在验证…':'继续工作'}}</button></form><p v-if="error">{{error}}</p></template><template v-else><p>{{requestProblem.message}}</p><button type="button" @click="requestProblem=null">知道了</button></template></aside></Teleport></template>
<style scoped>.request-recovery{position:fixed;z-index:99999;right:24px;bottom:24px;box-sizing:border-box;width:min(400px,calc(100vw - 32px));padding:20px;background:var(--xhc-surface,#fff);color:var(--xhc-text,#334962);border:1px solid #e5d5aa;border-radius:14px;box-shadow:0 12px 45px #14284726;font-size:13px}.request-recovery p{line-height:1.7;margin:8px 0}.request-recovery form{display:flex;align-items:flex-end;gap:10px}.request-recovery label{flex:1;min-width:0}.request-recovery input{box-sizing:border-box;width:100%;margin-top:6px;padding:10px;border:1px solid #ccd8e7;border-radius:7px;font:inherit}.request-recovery button{border:0;border-radius:7px;background:#3567b5;color:white;padding:10px 14px;min-height:44px;cursor:pointer;white-space:nowrap}.request-recovery button:disabled{opacity:.6}@media(max-width:600px){.request-recovery{right:16px;bottom:max(16px,env(safe-area-inset-bottom))}}</style>
