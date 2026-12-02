<script setup lang="ts">
import {computed,nextTick,ref,watch} from 'vue'
import Icon from './Icon.vue'
const props=defineProps<{widget:any;mobile?:boolean}>()
const selected=ref(0),tabs=ref<HTMLElement>()
const milestones=computed<any[]>(()=>props.widget.milestones||[])
const current=computed(()=>milestones.value[selected.value])
const prefix=computed(()=>'journey-'+props.widget.id)
watch(()=>props.widget.id,()=>selected.value=0)
watch(()=>milestones.value.length,n=>{if(selected.value>=n)selected.value=0})
async function navigate(e:KeyboardEvent,index:number){
 const key=e.key,count=milestones.value.length
 if(!count||!['ArrowLeft','ArrowRight','Home','End'].includes(key))return
 e.preventDefault()
 selected.value=key==='Home'?0:key==='End'?count-1:(index+(key==='ArrowRight'?1:-1)+count)%count
 await nextTick()
 const tab=tabs.value?.querySelector<HTMLButtonElement>('[aria-selected="true"]')
 tab?.focus({preventScroll:true});tab?.scrollIntoView({block:'nearest',inline:'nearest'})
}
</script>
<template>
 <section class="journey-story" :class="{'journey-mobile':mobile}" :data-widget="widget.id" :aria-label="widget.title">
  <header v-if="widget.showHeader!==false"><div class="journey-heading"><span class="journey-heading-icon"><Icon name="flag"/></span><div><h2>{{widget.title}}</h2><p v-if="widget.appearance?.caption">{{widget.appearance.caption}}</p></div></div></header>
  <template v-if="current">
   <div :id="prefix+'-panel'" class="journey-feature" role="tabpanel" :aria-labelledby="prefix+'-tab-'+selected" tabindex="0">
    <div class="journey-year"><span>{{current.date}}</span><i aria-hidden="true"/></div>
    <div :key="selected" class="journey-event"><h3>{{current.title}}</h3><p v-if="current.description">{{current.description}}</p></div>
    <span class="journey-position" aria-hidden="true">{{String(selected+1).padStart(2,'0')}} <i>/</i> {{String(milestones.length).padStart(2,'0')}}</span>
   </div>
   <div ref="tabs" class="journey-years" role="tablist" aria-label="选择发展年份"><button v-for="(m,i) in milestones" :id="prefix+'-tab-'+i" :key="i" type="button" role="tab" :aria-selected="selected===i" :aria-controls="prefix+'-panel'" :tabindex="selected===i?0:-1" @click="selected=i" @keydown="navigate($event,i)"><span>{{m.date}}</span><i aria-hidden="true"/></button></div>
  </template>
  <p v-else class="journey-empty">发展历程待维护</p>
 </section>
</template>
<style scoped>
.journey-story{--journey-ink:var(--focus-ink,#294466);--journey-muted:var(--focus-muted,#879ab1);--journey-line:var(--widget-border,#e3eaf4);display:flex;flex-direction:column;min-width:0;overflow:hidden;background:var(--widget-background,#fff);border:1px solid var(--journey-line);border-radius:14px}
.journey-story header{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:24px 28px 8px}
.journey-heading{display:flex;align-items:center;gap:12px}.journey-heading-icon{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:var(--portal-soft-surface,#edf3ff);color:#537ec1}.journey-heading-icon svg{width:17px;height:17px}
.journey-story h2{font-size:16px;color:var(--journey-ink);margin:0;font-weight:600}.journey-heading p{font-size:11px;color:var(--journey-muted);margin:6px 0 0}.journey-label{font-size:10px;letter-spacing:2.5px;color:var(--journey-muted)}
.journey-feature{position:relative;display:grid;grid-template-columns:minmax(170px,24%) 1fr;align-items:center;gap:35px;flex:1;min-height:150px;margin:16px 28px 14px;padding:20px 32px;border-radius:12px;background:linear-gradient(110deg,var(--portal-soft-surface,#f4f8ff),transparent 85%);overflow:auto}
.journey-year{display:flex;align-items:center;gap:24px;min-width:0}.journey-year>span{font-size:clamp(42px,5vw,76px);font-weight:650;letter-spacing:-3px;line-height:1.1;color:#5982bd;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.journey-year>i{width:1px;height:64px;background:var(--journey-line);margin-left:auto;flex:none}
.journey-event{animation:journey-appear .2s ease-out;padding-right:60px}.journey-event small{font-size:10px;letter-spacing:2px;color:var(--journey-muted)}.journey-event h3{color:var(--journey-ink);font-size:21px;line-height:1.55;margin:10px 0 8px;font-weight:550;overflow-wrap:anywhere}.journey-event p{font-size:13px;line-height:1.9;color:var(--journey-muted);white-space:pre-line;margin:0;overflow-wrap:anywhere}.journey-position{position:absolute;right:24px;bottom:22px;font-size:11px;color:var(--journey-muted);letter-spacing:1px}.journey-position i{font-style:normal;opacity:.5;margin:0 5px}
.journey-years{display:flex;gap:0;margin:0 28px 20px;overflow-x:auto;scrollbar-width:thin;scrollbar-color:#d6e0ee transparent}.journey-years button{position:relative;flex:1;min-width:76px;min-height:50px;border:0;background:transparent;color:var(--journey-muted);cursor:pointer;font:inherit;font-size:13px;text-align:center;border-radius:6px;transition:background-color .16s,color .16s}.journey-years button:after{content:'';position:absolute;bottom:8px;left:0;right:0;height:1px;background:var(--journey-line)}.journey-years button i{position:absolute;bottom:6px;left:calc(50% - 3px);width:6px;height:6px;border-radius:50%;background:#c1d0e4;z-index:1}.journey-years button span{display:block;padding-bottom:10px}.journey-years button[aria-selected=true]{color:#4778bf;font-weight:650}.journey-years button[aria-selected=true] i{background:#5485cd;box-shadow:0 0 0 4px var(--portal-soft-surface,#edf3ff)}.journey-years button:hover{background:var(--portal-soft-surface,#f4f7fc)}.journey-years button:focus-visible,.journey-feature:focus-visible{outline:2px solid #5c86cd;outline-offset:-2px}.journey-empty{padding:45px 25px;text-align:center;color:var(--journey-muted);font-size:12px}
.journey-mobile header{padding:20px 18px 6px}.journey-mobile .journey-label{font-size:8px;letter-spacing:1px}.journey-mobile .journey-feature{display:block;margin:12px 16px;padding:22px 20px 42px;min-height:235px}.journey-mobile .journey-year>span{font-size:48px;letter-spacing:-1.5px}.journey-mobile .journey-year>i{display:none}.journey-mobile .journey-event{padding:18px 0 0}.journey-mobile .journey-event h3{font-size:17px;margin-top:8px}.journey-mobile .journey-event p{font-size:12px}.journey-mobile .journey-position{right:20px;bottom:16px}.journey-mobile .journey-years{margin:0 16px 14px}.journey-mobile .journey-years button{min-width:68px;min-height:50px}
@keyframes journey-appear{from{opacity:.3;transform:translateY(4px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){.journey-event{animation:none}.journey-years button{transition:none}}
</style>
