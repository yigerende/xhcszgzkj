<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import {useAuth} from './auth'
const auth=useAuth()
const clock=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'long',day:'numeric',weekday:'long'})
const today=ref(clock.format(new Date()))
let timer:ReturnType<typeof setTimeout>
function refreshDate(){
 clearTimeout(timer)
 const now=Date.now()
 today.value=clock.format(now)
 timer=setTimeout(refreshDate,86400000-((now+8*3600000)%86400000))
}
onMounted(()=>{refreshDate();document.addEventListener('visibilitychange',refreshDate)})
onBeforeUnmount(()=>{clearTimeout(timer);document.removeEventListener('visibilitychange',refreshDate)})
</script>
<template>
 <div class="portal-account-greeting">
  <h1>欢迎回来，{{auth.user?.displayName||auth.user?.username}}</h1>
  <time>今天是 {{today}}</time>
 </div>
</template>
<style scoped>
.portal-account-greeting{min-width:0;text-align:left}
.portal-account-greeting h1{margin:0;color:var(--pc-ink,inherit);font-size:clamp(18px,1.45vw,24px);font-weight:650;line-height:1.4;letter-spacing:-.02em;overflow-wrap:anywhere}
.portal-account-greeting time{display:block;margin-top:4px;color:var(--pc-muted,#617285);font-size:13px;line-height:1.5}
</style>
