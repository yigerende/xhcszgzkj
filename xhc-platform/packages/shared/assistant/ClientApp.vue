<script setup lang="ts">
import {ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useAuth} from '../auth'
import {branding} from '../branding'
import BrandBadge from '../BrandBadge.vue'
import Denied from './Denied.vue'
import Modal from './AssistantModal.vue'
import DownloadCenter from './DownloadCenter.vue'
import ActivityNotice from '../ActivityNotice.vue'
import {clientUrl} from './urls'
defineProps<{mobile:boolean}>()
const auth=useAuth(),route=useRoute(),router=useRouter()
const downloads=ref(false)
const username=ref(''),password=ref(''),error=ref(''),busy=ref(false)
watch(()=>auth.user?.username,()=>{password.value='';username.value='';downloads.value=false})
async function login(){
 if(busy.value)return
 if(!username.value.trim()||!password.value){error.value='请输入账号和密码';return}
 busy.value=true;error.value=''
 try{await auth.login(username.value.trim(),password.value);password.value='';const target=await auth.navigate('/assistant',false,new AbortController().signal);if(target===false)return;await router.replace({path:target,query:target==='/assistant'?{...route.query}:{}})}catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
</script>
<template>
 <div v-if="!auth.ready" class="client-loading" role="status">正在连接企业工作空间…</div>
 <div v-else-if="!auth.user" class="client-login" :class="{'is-mobile':mobile}">
  <div class="login-brand"><BrandBadge :mark="branding.assistantMark" :theme="branding.assistantTheme" :image="branding.assistantImageUrl" :motion="branding.assistantMotion"/><b>{{branding.assistantName}}</b><button class="btn login-download" @click="downloads=true">下载客户端</button></div>
  <main><div class="login-story"><div class="login-orbit" aria-hidden="true"><i/><i/><BrandBadge :mark="branding.assistantMark" :theme="branding.assistantTheme" :image="branding.assistantImageUrl" :motion="branding.assistantMotion"/></div></div>
  <form @submit.prevent="login" class="assistant-login-card"><h1>登录{{branding.assistantName}}</h1><label>企业账号<input v-model="username" autocomplete="username" autocapitalize="none" :spellcheck="false" placeholder="请输入企业账号" :disabled="busy"></label><label>密码<input v-model="password" type="password" autocomplete="current-password" placeholder="请输入密码" :disabled="busy"></label><div v-if="error||auth.error" role="alert" class="error-note">{{error||auth.error}}</div><button class="btn primary" :disabled="busy">{{busy?'正在登录…':'登录工作空间'}}</button><a v-if="clientUrl(mobile?'mobile':'portal')" :href="clientUrl(mobile?'mobile':'portal')">返回企业系统</a></form></main>
  <footer>芯华超 · 企业专属工作空间</footer><Modal v-if="downloads" title="客户端下载" subtitle="电脑工作空间 · 安装包暂未发布" @close="downloads=false"><DownloadCenter/></Modal>
 </div>
 <Denied v-else-if="!auth.can('agent:read')||!auth.canPath('/assistant')" :mobile="mobile"/><router-view v-else :key="auth.user.username"/>
 <ActivityNotice/>
</template>
<style scoped>
.client-loading{display:grid;place-items:center;height:100dvh;color:#7d8ba1}.client-login{min-height:100dvh;background:radial-gradient(ellipse at 20% 70%,#dde9ff88,transparent 55%),#f8faff;padding:32px 5vw}.login-download{margin-left:auto;font-size:12px}.login-brand{display:flex;align-items:center;gap:12px;font-size:19px}.client-login main{max-width:1060px;margin:8vh auto 0;display:flex;justify-content:space-between;gap:60px;align-items:center}.login-story{flex:1}.login-story>span{font-size:11px;letter-spacing:3px;color:#8497b5}.login-story h1{font-size:44px;line-height:1.6;letter-spacing:-1px;margin:18px 0}.login-story em{font-style:normal;color:#3768d6}.login-story p{color:#8897ae}.login-orbit{width:260px;height:180px;position:relative;display:grid;place-items:center}.login-orbit i{position:absolute;width:240px;height:120px;border:1px solid #d6e1f6;border-radius:50%;transform:rotate(-20deg)}.login-orbit i+i{transform:rotate(30deg);width:190px}.login-orbit :deep(.brand-frame){width:90px;height:90px}.assistant-login-card{width:375px;padding:34px;background:#fff;border:1px solid #e1e8f3;border-radius:20px;box-shadow:0 20px 60px #3553870b}.assistant-login-card small{color:#86a0c4;font-size:11px}.assistant-login-card h1{font-size:26px;margin:14px 0 4px}.assistant-login-card p{font-size:12px;color:#929fb1;margin-bottom:26px}.assistant-login-card label{display:block;font-size:12px;color:#5c6e86;margin:16px 0}.assistant-login-card input{display:block;margin-top:8px;width:100%;height:45px;border:1px solid #dde5f0;border-radius:9px;padding:0 12px;background:#fcfdff;outline-color:#729bea}.assistant-login-card .btn{width:100%;height:44px;margin:15px 0}.assistant-login-card>a{display:block;text-align:center;font-size:12px}.login-fine{text-align:center;color:#a1adbd;font-size:10px;margin-top:20px}.client-login footer{margin-top:6vh;text-align:center;color:#a1adbd;font-size:11px}.is-mobile .login-story{display:none}.is-mobile main{display:block;margin:10vh auto 0}.is-mobile .assistant-login-card{width:min(375px,100%);margin:auto}@media(max-width:680px){.login-story{display:none}.client-login main{display:block;margin-top:10vh}.assistant-login-card{width:min(375px,100%);margin:auto;padding:28px}.client-login{padding:25px 20px}}
</style>
