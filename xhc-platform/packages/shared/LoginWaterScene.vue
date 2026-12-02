<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import Icon from './Icon.vue'
import {shanghaiToday} from './portal-period'
import waterFilm from './assets/login-water.webm'
import waterPoster from './assets/login-water.webp'

const props = defineProps<{ compact?: boolean }>()
const film=ref<HTMLVideoElement>()
const animate=ref(false)
const media=window.matchMedia(props.compact ? '(prefers-reduced-motion:no-preference)' : '(min-width:901px) and (prefers-reduced-motion:no-preference)')
const today=new Date(shanghaiToday()+'T12:00:00+08:00')
const dateText=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit'}).format(today)
const weekday=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',weekday:'long'}).format(today)
function playback(){
 animate.value=media.matches
 if(!film.value)return
 if(document.hidden||!animate.value)film.value.pause()
 else void film.value.play().catch(()=>{})
}
onMounted(()=>{
 playback()
 media.addEventListener('change',playback)
 document.addEventListener('visibilitychange',playback)
})
onBeforeUnmount(()=>{
 media.removeEventListener('change',playback)
 document.removeEventListener('visibilitychange',playback)
})
</script>
<template>
 <div class="liquid-scene" :class="{compact}">
  <div class="liquid-sphere" aria-hidden="true">
   <img :src="waterPoster" width="640" height="640" alt="">
   <video v-if="animate" ref="film" :src="waterFilm" :poster="waterPoster" muted loop playsinline @loadeddata="playback"/>
  </div>
  <div class="glass-card glass-date"><div><Icon name="calendar"/>工作日历</div><p><strong>{{dateText}}</strong><small>{{weekday}}</small></p></div>
  <div class="glass-card glass-crm"><div><Icon name="users"/>销售协同</div><p><strong>CRM</strong><small>客户管理</small></p></div>
  <div class="glass-card glass-stock"><div><Icon name="boxes"/>供应链</div><p><strong>进销存</strong></p></div>
  <div class="glass-card glass-flow"><div><Icon name="gitBranch"/>流程审批</div>
   <div class="flow-route"><span>发起</span><i/><span>审批</span><i/><span>归档</span></div>
  </div>
 </div>
</template>
<style scoped>
.liquid-scene{position:relative;isolation:isolate;width:min(100%,685px);aspect-ratio:1.28;margin:auto;container-type:inline-size}
.liquid-sphere{position:absolute;inset:0;display:grid;place-items:center;pointer-events:none}
.liquid-sphere img,.liquid-sphere video{position:absolute;height:100%;max-width:100%;width:auto;object-fit:contain;mask-image:radial-gradient(closest-side,#000 85%,transparent 100%)}
.glass-card{--ink:#297bc2;position:absolute;min-width:23%;padding:clamp(10px,2.1cqw,17px) clamp(12px,2.7cqw,20px);border:1px solid #ffffff91;border-radius:10px;background:linear-gradient(125deg,#ffffff99,#f8fdff52);box-shadow:0 4px 16px #496d9e0c,inset 0 0 10px #ffffff26;color:#1d354f;backdrop-filter:blur(4px);font-size:clamp(11px,1.9cqw,14px)}
.glass-card>div:first-child{display:flex;gap:7px;align-items:center;font-weight:600}
.glass-card .icon{width:1.12em;height:1.12em;color:var(--ink);flex:none}
.glass-card p{display:flex;align-items:baseline;gap:7px;margin:6px 0 0}
.glass-card strong{font:580 clamp(23px,4.6cqw,36px)/1.12 'Segoe UI','Microsoft YaHei',sans-serif;letter-spacing:-.025em;color:#193047}
.glass-card small{color:#586b80;font-size:clamp(10px,1.6cqw,12px)}
.glass-date{top:10%;right:8%;--ink:#ca9136}
.glass-crm{top:28%;left:3%}
.glass-stock{right:2%;top:52%;--ink:#1298a3}
.glass-stock strong{font-size:clamp(19px,3.6cqw,28px);letter-spacing:.04em}
.glass-flow{bottom:10%;left:9%;--ink:#c78c46}
.flow-route{display:flex;align-items:center;gap:6px;font-size:clamp(10px,1.7cqw,13px);margin-top:10px}
.flow-route i{width:clamp(10px,2.5cqw,19px);height:1px;background:linear-gradient(90deg,#70b3d9,#c5d7e4)}
.flow-route span:first-child{color:#217bac}
.compact { width: 100%; aspect-ratio: 1.26; }
.compact .glass-card {
 min-width: 0; padding: clamp(6px,1.9cqw,10px) clamp(8px,2.8cqw,15px); border-color: #ffffffc9;
 background: linear-gradient(115deg,#ffffffca,#eff8ff98); backdrop-filter: blur(5px);
 border-radius: 9px; font-size: clamp(10px,2.7cqw,13px); white-space: nowrap;
}
.compact .glass-card strong { font-size: clamp(17px,4.8cqw,25px); }
.compact .glass-card p { margin-top: 4px; }
.compact .glass-date { top: 4%; right: 4%; }
.compact .glass-crm { left: 0; }
.compact .glass-stock { right: 0; top: 54%; }
.compact .glass-flow { bottom: 3%; left: 8%; }
.compact .flow-route { gap: 4px; margin-top: 4px; }
.compact .flow-route i { width: 9px; }
@media (max-width: 1080px) { .compact { max-width: 365px; aspect-ratio: 1.55; } }
@media (max-width: 900px) { .liquid-scene:not(.compact) { display: none; } }
@media (max-width: 700px) { .compact { max-width: 310px; aspect-ratio: 1.65; } }
</style>
