<script setup lang="ts">
import {computed,ref,watch,onMounted,onBeforeUnmount} from 'vue'
import {usePortalPreview} from './portal-preview'
import {useRouter} from 'vue-router'
const previewData=usePortalPreview(),router=useRouter()
function previewSlide(){
 const target=link.value,entry=slide.value
 if(entry&&target)previewData({title:entry.title,section:props.widget.title,noticeId:props.fieldReport?entry.noticeId:undefined,fields:[{label:'摘要',value:entry.subtitle}],action:'阅读全文',open:()=>router.push(target)})
}
import {useAuth} from './auth'
import Icon from './Icon.vue'
import Logo from './Logo.vue'
import PortalMilestoneStory from './PortalMilestoneStory.vue'
const props=defineProps<{widget:any;mobile?:boolean;dynamic?:boolean;preview?:boolean;editorial?:boolean;campus?:boolean;fieldReport?:boolean}>(),auth=useAuth()
const searchTerm=ref('')
const suggestions=computed(()=>String(props.widget.query||'').split(/[，,]/).map(s=>s.trim()).filter(Boolean).slice(0,4))
function submitSearch(){if(!props.preview)window.dispatchEvent(new CustomEvent('xhc:portal-search',{detail:searchTerm.value.trim()}))}
const index=ref(0),paused=ref(false),hover=ref(false),focused=ref(false),failedImages=ref(new Set<string>()),hidden=ref(document.hidden),reduced=ref(false),onscreen=ref(true),root=ref<HTMLElement>()
const slides=computed<any[]>(()=>props.widget.slides||[]),slide=computed(()=>slides.value[index.value])
const lightning=computed(()=>props.widget.paginationStyle==='lightning')
const triangles=computed(()=>props.widget.paginationStyle==='triangles')
const chevrons=computed(()=>props.campus||triangles.value)
const showPlayback=computed(()=>props.widget.showPlayback!==false)
const lightningOnly=computed(()=>lightning.value&&!showPlayback.value)
watch(showPlayback,show=>{if(!show)paused.value=false})
const link=computed(()=>{
 const current=slide.value
 if(current?.noticeId){
  const path=auth.user?.menus.find(m=>m.pageKey==='notices')?.path
  return path&&auth.can('notices:read')?{path,query:{notice:current.noticeId}}:undefined
 }
 return auth.user?.menus.find(m=>m.id===current?.menuId)?.path
})
const expandedYears=ref(false)
const years=computed<any[]>(()=>props.widget.milestones||[])
const highlights=computed(()=>{const marked=years.value.filter(m=>m.featured);return marked.length?marked:years.value.slice(0,4)})
watch(()=>props.widget.id,()=>{expandedYears.value=false})
let swipe:{x:number;y:number}|undefined
function touchStart(e:TouchEvent){const t=e.touches[0];if(t)swipe={x:t.clientX,y:t.clientY}}
function touchEnd(e:TouchEvent){const t=e.changedTouches[0];if(swipe&&t&&slides.value.length>1){const x=t.clientX-swipe.x,y=t.clientY-swipe.y;if(Math.abs(x)>48&&Math.abs(x)>Math.abs(y)*1.5)move(x<0?1:-1)}swipe=undefined}
let timer:ReturnType<typeof setTimeout>|undefined,observer:IntersectionObserver|undefined,motion:MediaQueryList|undefined
function stop(){if(timer)clearTimeout(timer);timer=undefined}
const intervalMs=computed(()=>Math.max(5,Number(props.widget.interval)||7)*1000)
const playing=computed(()=>props.widget.type==='carousel'&&!props.preview&&slides.value.length>1&&props.widget.autoplay!==false&&!paused.value&&!hover.value&&!focused.value&&!hidden.value&&!reduced.value&&onscreen.value)
const cycle=ref(0)
function schedule(){
 stop()
 if(!playing.value)return
 cycle.value++
 timer=setTimeout(()=>move(1),intervalMs.value)
}
function move(step:number){if(!slides.value.length)return;index.value=(index.value+step+slides.value.length)%slides.value.length;schedule()}
function navigateSlide(event:KeyboardEvent,step:number){
 if(event.target instanceof HTMLInputElement||!slides.value.length)return
 event.preventDefault();move(step)
}
function focusOut(e:FocusEvent){if(!root.value?.contains(e.relatedTarget as Node|null))focused.value=false}
function togglePlayback(){paused.value=!paused.value;if(!paused.value)focused.value=false}
function visibility(){hidden.value=document.hidden}
function preference(){reduced.value=!!motion?.matches}
watch([playing,intervalMs,()=>slides.value.length],schedule)
watch(()=>props.widget.id,()=>{index.value=0;schedule()})
watch(()=>slides.value.length,n=>{if(index.value>=n)index.value=0})
onMounted(()=>{motion=matchMedia('(prefers-reduced-motion: reduce)');preference();motion.addEventListener('change',preference);document.addEventListener('visibilitychange',visibility);observer=new IntersectionObserver(entries=>{onscreen.value=entries[0]?.isIntersecting??true});if(root.value)observer.observe(root.value);schedule()})
onBeforeUnmount(()=>{stop();observer?.disconnect();motion?.removeEventListener('change',preference);document.removeEventListener('visibilitychange',visibility)})
</script>
<template>
 <section v-if="widget.type==='carousel'" ref="root" class="company-carousel" :data-motion-paused="!playing" :class="[slide?.style||'blue',{'campus-hero':campus,'is-mobile':mobile,'is-editorial':mobile&&editorial}]" :data-widget="widget.id" :style="{height:mobile?(editorial?'306px':'290px'):(widget.height||318)+'px'}" role="region" aria-roledescription="轮播" :aria-label="widget.title" tabindex="0" @mouseenter="hover=true" @mouseleave="hover=false" @focusin="focused=true" @focusout="focusOut" @touchstart.passive="touchStart" @touchend.passive="touchEnd" @touchcancel="swipe=undefined" @keydown.left="navigateSlide($event,-1)" @keydown.right="navigateSlide($event,1)">
  <div v-if="!slides.length" class="company-art" aria-hidden="true"><div class="company-orbit orbit-one"/><div class="company-orbit orbit-two"/><div class="company-chip"><Logo monochrome/></div><i v-for="n in 5" :key="n" :style="{'--n':n}"/></div>
  <Transition name="company-fade" :mode="dynamic?undefined:'out-in'" @before-leave="el=>el.setAttribute('inert','')"><div v-if="slide" :key="index" class="company-slide" :aria-live="paused?'polite':'off'"><img v-if="slide.imageId&&!failedImages.has(slide.imageId)" @error="failedImages.add(slide.imageId)" decoding="async" :fetchpriority="index===0?'high':'auto'" :src="(preview?'/api/admin':'/api')+'/portal'+(preview?'s':'')+'/files/'+slide.imageId" :alt="slide.title||widget.title" :loading="index===0?'eager':'lazy'"/><div v-else-if="slide.style==='powerDesign'" class="power-scene" :class="{'power-running':dynamic&&!hidden&&onscreen&&!paused}" aria-hidden="true"><div class="power-board"><svg viewBox="0 0 1500 820" preserveAspectRatio="none"><path pathLength="100" d="M974.7 463.9 L1118.9 517.3 L1251.1 499.2 L1461.8 573.0 L1496.7 612.0" style="--offset:-0.0s"/><path pathLength="100" d="M625.6 347.9 L531.1 312.3 L521.9 255.3 L406.7 214.4 L365.1 218.3" style="--offset:-2.3s"/><path pathLength="100" d="M911.1 536.3 L1031.3 584.9 L1089.6 694.0 L1326.7 796.3 L1363.1 851.4" style="--offset:-4.6s"/><path pathLength="100" d="M535.1 415.8 L427.7 371.1 L299.0 385.4 L179.5 332.1 L131.0 337.1" style="--offset:-6.8999999999999995s"/><path pathLength="100" d="M492.3 447.8 L353.7 387.4 L221.8 402.1 L104.5 347.1 L54.9 352.3" style="--offset:-9.2s"/></svg></div></div><div v-else-if="slide.style==='energy'" class="campus-scene" :class="{'scene-running':dynamic&&!hidden&&onscreen}" aria-hidden="true"><i v-for="n in 3" :key="n" class="campus-turbine"><span><b/><b/><b/></span></i></div><div v-else class="company-art" aria-hidden="true"><div class="company-orbit orbit-one"/><div class="company-orbit orbit-two"/><div class="company-chip"><Logo monochrome/></div></div><div class="company-slide-shade"/><div class="company-slide-copy"><small v-if="slide.eyebrow">{{slide.eyebrow}}</small><h2>{{slide.title}}</h2><p v-if="slide.subtitle">{{slide.subtitle}}</p><a v-if="slide.noticeId&&link&&!preview" :href="router.resolve(link).href" @click.prevent="previewSlide">{{slide.actionLabel||'阅读全文'}} <Icon name="arrowRight"/></a><router-link v-else-if="link&&!preview" :to="link">{{slide.actionLabel||(slide.noticeId?'阅读全文':'了解更多')}} <Icon name="arrowRight"/></router-link></div></div><div v-else class="company-carousel-empty"><h2>轮播内容待发布</h2></div></Transition>
  <form v-if="campus&&!fieldReport" class="campus-search" role="search" @submit.prevent="submitSearch">
    <Icon name="search"/><input v-model="searchTerm" type="search" aria-label="搜索公司门户" placeholder="搜索业务、流程、公告或资料" maxlength="100" :disabled="preview"><button type="submit" aria-label="提交门户搜索" :disabled="preview"><Icon name="arrowRight"/></button>
  </form>
  <div v-if="campus&&!fieldReport&&suggestions.length" class="campus-hot"><span>常用搜索</span><button v-for="term in suggestions" :key="term" type="button" :disabled="preview" @click="searchTerm=term;submitSearch()">{{term}}</button></div>
  <i v-if="dynamic&&playing&&!triangles" :key="cycle" class="portal-slide-progress" aria-hidden="true" :style="{animationDuration:intervalMs+'ms'}"/>
  <template v-if="slides.length>1">
   <button type="button" class="carousel-previous" :class="chevrons ? 'campus-paddle' : 'carousel-edge'" aria-label="上一张轮播" title="上一张" @click="move(-1)"><svg :viewBox="chevrons ? '0 0 32 64' : '0 0 24 24'" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path :d="chevrons ? 'M30 2 2 32l28 30' : 'M19 12H5m6-6-6 6 6 6'"/></svg></button>
   <button type="button" class="carousel-next" :class="chevrons ? 'campus-paddle' : 'carousel-edge'" aria-label="下一张轮播" title="下一张" @click="move(1)"><svg :viewBox="chevrons ? '0 0 32 64' : '0 0 24 24'" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path :d="chevrons ? 'M2 2l28 30L2 62' : 'M5 12h14m-6-6 6 6-6 6'"/></svg></button>
  </template>
  <div v-if="slides.length>1||(!triangles&&!lightningOnly)" :class="triangles?'carousel-triangle-footer':lightningOnly?'carousel-lightning-footer':'company-carousel-footer'"><span v-if="!triangles&&!lightningOnly">{{slides.length?String(index+1).padStart(2,'0'):'—'}} <i>/</i> {{slides.length?String(slides.length).padStart(2,'0'):'—'}}</span><div v-if="slides.length>1" :class="triangles?'carousel-triangles':lightning?'carousel-bolts':'company-dots'" role="group" aria-label="轮播翻页">
   <button v-for="(s,i) in slides" :key="i" type="button" :class="{active:i===index}" :aria-label="'查看第 '+(i+1)+' 张轮播'" :aria-current="i===index?'true':undefined" @click="index=i;schedule()">
    <svg v-if="lightning" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M12.2 1.7 3.7 11h5.4l-1.3 7.3 8.5-10h-5.4z"/></svg>
   </button>
  </div><div v-if="showPlayback" class="company-carousel-actions"><div v-if="slides.length>1" class="company-carousel-controls" role="group" aria-label="轮播控制">
   <button type="button" class="carousel-playback" :aria-label="paused?'播放轮播':'暂停轮播'" :title="paused?'播放轮播':'暂停轮播'" :aria-pressed="paused" @click="togglePlayback">
    <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path v-if="paused" d="M9 5.5 19 12 9 18.5Z" fill="currentColor"/><g v-else fill="currentColor"><rect x="7" y="5.5" width="3.5" height="13" rx="1"/><rect x="13.5" y="5.5" width="3.5" height="13" rx="1"/></g></svg>
   </button>

  </div><span v-else>企业影像 · 精彩待续</span></div></div>
 </section>
 <section v-else-if="widget.timelineStyle==='milestones'" class="journal-history" :class="{'journal-history-mobile':mobile}" :data-widget="widget.id">
   <header v-if="widget.showHeader!==false"><h2>{{widget.title}}</h2><button v-if="years.length>highlights.length" type="button" :aria-expanded="expandedYears" @click="expandedYears=!expandedYears">{{expandedYears?'收起历程':'完整历程'}} <span aria-hidden="true">{{expandedYears?'↑':'↗'}}</span></button></header>
   <ol v-if="years.length"><li v-for="(m,i) in (expandedYears||widget.showHeader===false?years:highlights)" :key="i"><time>{{m.date}}</time><b>{{m.title}}</b><p v-if="m.description">{{m.description}}</p></li></ol>
   <p v-else>发展历程待维护</p>
 </section>
 <PortalMilestoneStory v-else-if="widget.timelineStyle==='story'" :widget="widget" :mobile="mobile"/>
 <section v-else ref="root" class="company-timeline" :data-widget="widget.id" :class="{'is-mobile':mobile,'is-editorial':mobile&&editorial}"><header><span class="company-title-icon"><Icon name="flag"/></span><div><h2>{{widget.title}}</h2></div></header><div v-if="widget.milestones?.length" class="company-milestones" tabindex="0" aria-label="发展历程，横向滚动查看"><article v-for="(m,i) in widget.milestones" :key="i"><strong>{{m.date}}</strong><i/><h3>{{m.title}}</h3><p>{{m.description}}</p></article></div><div v-else class="company-timeline-empty"><div class="company-empty-track" aria-hidden="true"><i/><i/><i/><i/></div><Icon name="flag"/><b>每一步成长，值得记录</b><p>发展历程待维护</p></div></section>
</template>
<style scoped>
.company-carousel{position:relative;isolation:isolate;overflow:hidden;min-height:160px;border-radius:16px;background:linear-gradient(112deg,#102749,#1a4a91 65%,#4386d4);color:white;border:0;outline-offset:3px}.company-carousel.indigo{background:linear-gradient(115deg,#202347,#3e438d 65%,#7082cf)}.company-carousel.teal{background:linear-gradient(115deg,#123741,#1d6778 65%,#46a3b4)}.company-slide{position:absolute;inset:0}.company-slide>img{width:100%;height:100%;object-fit:cover}.company-slide-shade{position:absolute;inset:0;background:linear-gradient(90deg,#081a3ccc,#122e5d50 65%,transparent)}.company-slide-copy{position:absolute;left:5%;top:19%;max-width:65%}.company-slide-copy{right:5%;overflow:hidden;bottom:86px}.company-slide-copy h2,.company-slide-copy p{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}.company-slide-copy small{font-size:11px;letter-spacing:2px;opacity:.75}.company-slide-copy h2{color:white;font-size:clamp(24px,2.3vw,38px);letter-spacing:1px;margin:16px 0 12px;line-height:1.35}.company-slide-copy p{font-size:13px;color:#dce9fc;line-height:1.9;max-width:540px}.company-slide-copy a{display:inline-flex;gap:20px;align-items:center;color:white;margin-top:22px;font-size:12px}.company-slide-copy a .icon{width:16px}.company-carousel-footer{position:absolute;bottom:0;inset-inline:0;z-index:2;display:flex;align-items:center;gap:24px;padding:17px 5%;border-top:1px solid #ffffff15;background:#10244220;font-size:12px;color:#e1edfc}.company-carousel-footer>span{font-variant-numeric:tabular-nums;letter-spacing:2px}.company-carousel-footer i{opacity:.35;font-style:normal;margin:0 7px}.company-carousel-actions{display:flex;gap:7px;align-items:center;margin-left:auto}.company-carousel-controls{display:flex;align-items:center}
.company-carousel-controls button,.carousel-edge{display:grid;place-items:center;padding:0;color:#e5edf7;cursor:pointer;transition:opacity .2s,background-color .2s,transform .2s}
.company-carousel-controls button{width:36px;height:32px;border:0;border-radius:8px;background:#ffffff0b}
.company-carousel-controls button svg,.carousel-edge svg{display:block;width:18px;height:18px}
.company-carousel-controls button:hover{background:#ffffff17;color:#fff}
.company-carousel-controls button:active{transform:scale(.94)}
.carousel-edge{position:absolute;z-index:3;top:calc(50% - 32px);transform:translateY(-50%);width:40px;height:56px;border:1px solid #ffffff10;background:#c6dcff10;backdrop-filter:blur(8px);opacity:.36}
.carousel-previous{left:0;border-left:0;border-radius:0 12px 12px 0}
.carousel-next{right:0;border-right:0;border-radius:12px 0 0 12px}
.company-carousel:hover .carousel-edge,.company-carousel:focus-within .carousel-edge{opacity:.75}
.company-carousel .carousel-edge:hover,.company-carousel .carousel-edge:focus-visible{opacity:1;background:#d6e6ff26}
.company-carousel .carousel-edge:active{background:#d6e6ff38;transform:translateY(-50%) scale(.94)}
.company-carousel .company-carousel-controls button:focus-visible{outline:2px solid #c5dfff;outline-offset:1px;background:#ffffff1c}
.is-mobile .carousel-edge{width:44px;height:48px;top:calc(50% - 52px);opacity:.55}
.is-editorial .carousel-edge{top:102px}
@media(hover:none){.carousel-edge{opacity:.6}}
@media(prefers-reduced-motion:reduce){.company-carousel-controls button,.carousel-edge{transition:none}.company-carousel-controls button:active{transform:none}.company-carousel .carousel-edge:active{transform:translateY(-50%)}}
.company-carousel-actions span{font-size:10px;letter-spacing:2px;color:#cedcf3}.company-dots{display:flex;gap:6px}.company-dots button{width:20px;min-height:24px;padding:10px 0;border:0;background:transparent;cursor:pointer}.company-dots button:before{content:'';display:block;height:3px;border-radius:3px;background:#ffffff50}.company-dots .active{width:36px}.company-dots .active:before{background:white}.company-art{position:absolute;inset:0;overflow:hidden;pointer-events:none;background:radial-gradient(ellipse at 70% 0%,#9cd1ff25,transparent 65%),repeating-linear-gradient(0deg,transparent 0 39px,#ffffff04 40px),repeating-linear-gradient(90deg,transparent 0 39px,#ffffff04 40px)}.company-orbit{position:absolute;right:7%;top:-10%;width:310px;height:310px;border:1px solid #d1e4ff30;border-radius:45px;transform:rotate(-28deg)}.orbit-two{right:12%;top:13%;width:240px;height:240px;border-color:#ffffff15;transform:rotate(-28deg)}.company-chip{position:absolute;right:14%;top:19%;display:grid;place-items:center;width:132px;height:132px;border-radius:30px;transform:rotate(-15deg);background:linear-gradient(135deg,#92c1ff25,#c0dfff08);border:1px solid #b5daff70;box-shadow:18px 18px 50px #08275240,inset 1px 1px 0 #ffffff33;color:#b9d6ff}.company-chip svg{width:58px;height:58px}.company-art>i{position:absolute;width:5px;height:5px;border-radius:50%;background:#9fccff;right:calc(8% + var(--n)*4%);top:calc(8% + var(--n)*12%);box-shadow:0 0 15px #a0d3ff}.company-carousel-empty{position:relative;z-index:1;padding:42px 5% 90px;max-width:70%}.company-empty-kicker{font-size:11px;letter-spacing:3px;color:#c5d9f5}.company-carousel-empty h2{font-size:32px;font-weight:600;letter-spacing:2px;color:white;margin:20px 0 13px}.company-carousel-empty p{font-size:13px;color:#c8dafa}.company-carousel-empty small{display:block;font-size:10px;color:#a6c3e7;margin-top:12px}.company-fade-enter-active,.company-fade-leave-active{transition:opacity .32s,transform .32s}.company-fade-enter-from{opacity:0;transform:translateX(10px)}.company-fade-leave-to{opacity:0;transform:translateX(-6px)}
.company-timeline{background:var(--widget-background,#fff);border:1px solid var(--widget-border,#e3eaf4);border-radius:14px;min-width:0;overflow:hidden}.company-timeline header{display:flex;gap:13px;align-items:center;padding:22px 25px 12px}.company-title-icon{display:grid;place-items:center;width:36px;height:36px;background:#edf3fc;color:#4a73b3;border-radius:10px}.company-timeline header small{font-size:9px;color:#94a5be;letter-spacing:1.6px}.company-timeline h2{margin:5px 0 0;font-size:15px;color:#2e4564}.company-milestones{display:flex;overflow-x:auto;padding:24px 28px 30px}.company-milestones article{min-width:220px;flex:1;position:relative;padding-right:28px}.company-milestones strong{font-size:24px;font-weight:550;color:#4274bf;letter-spacing:.5px}.company-milestones article>i{display:block;height:2px;background:#dce7f7;margin:22px -28px 25px 0;position:relative}.company-milestones article>i:before{content:'';position:absolute;top:-4px;left:0;width:10px;height:10px;border-radius:50%;background:#4a79c5;box-shadow:0 0 0 5px #edf3fc}.company-milestones h3{font-size:13px;color:#3b506e;font-weight:600}.company-milestones p{font-size:12px;color:#8595ab;line-height:1.9;margin:9px 0 0;max-width:270px}.company-timeline-empty{position:relative;display:flex;align-items:center;justify-content:center;flex-direction:column;min-height:170px;color:#8397b2;gap:10px}.company-timeline-empty>.icon{width:23px;height:23px;color:#90afd9}.company-timeline-empty b{font-size:13px;color:#627d9f;font-weight:500}.company-timeline-empty p{font-size:11px;margin:0}.company-empty-track{position:absolute;inset:45% 8% auto;border-top:1px solid #e8eef7;display:flex;justify-content:space-between;z-index:0;opacity:.6}.company-empty-track i{height:7px;width:7px;background:#b9cce6;border-radius:50%;margin-top:-4px}.company-timeline-empty>:not(.company-empty-track){position:relative;background:var(--widget-background,#fff);padding-inline:12px}
.is-mobile.company-carousel{min-height:258px;border-radius:13px}.is-mobile .company-carousel-empty{padding:28px 22px 80px;max-width:78%}.is-mobile .company-carousel-empty h2{font-size:24px}.is-mobile .company-chip{right:-20px;top:50px;width:100px;height:100px;opacity:.6}.is-mobile .company-orbit{right:-110px}.is-mobile .company-slide-copy{left:22px;max-width:80%;top:30px}.is-mobile .company-slide-copy h2{font-size:25px}.is-mobile .company-slide-copy p{font-size:12px}.is-mobile .company-carousel-actions button{width:44px;height:44px}.is-mobile .company-carousel-footer{padding:8px 18px;display:grid;grid-template-columns:auto 1fr;gap:0 14px}.is-mobile .company-dots{grid-column:1/-1;grid-row:2;justify-content:center;gap:4px}.is-mobile .company-dots button{width:26px;min-height:32px}.is-mobile .company-dots button.active{width:36px}.is-mobile .company-slide-copy{bottom:104px}.is-mobile .company-slide-copy h2{margin:8px 0;font-size:23px}.is-mobile .company-slide-copy p{margin:0;font-size:12px;-webkit-line-clamp:1}.is-mobile .company-slide-copy a{margin-top:10px}.company-carousel button:focus-visible,.company-carousel a:focus-visible{outline:2px solid white;outline-offset:3px}.company-carousel button:hover{background-color:#ffffff20}.is-mobile .company-carousel-actions span{font-size:9px;letter-spacing:0}.is-mobile .company-timeline header{padding:18px}.is-mobile .company-milestones{padding:20px}.is-mobile .company-milestones article{min-width:200px}@media(prefers-reduced-motion:reduce){.company-fade-enter-active,.company-fade-leave-active{transition:none}}
.is-editorial.company-carousel{min-height:306px;border-radius:18px;border:0;background:#112944;box-shadow:0 8px 20px #17375f15}
.is-editorial .company-slide>img{height:205px;object-position:76% center;object-fit:cover}
.is-editorial .company-slide-shade{background:linear-gradient(180deg,transparent 15%,#11294408 32%,#112944b8 54%,#112944 73%)}
.is-editorial .company-slide-copy{left:20px;right:20px;top:auto;bottom:56px;max-width:none;overflow:visible}
.is-editorial .company-slide-copy small{font-size:8px;letter-spacing:1.7px;color:#c2d8f4;opacity:.85}
.is-editorial .company-slide-copy h2{font-size:23px;letter-spacing:.1px;line-height:1.35;margin:7px 0 6px;font-weight:650}
.is-editorial .company-slide-copy p{color:#c6d6e9;font-size:11px;line-height:1.7;-webkit-line-clamp:2}
.is-editorial .company-slide-copy a{margin-top:7px;font-size:11px;min-height:28px}
.is-editorial:has(.company-slide-copy a){min-height:340px}
.is-editorial .company-carousel-footer{display:flex;align-items:center;gap:10px;padding:0 14px 4px;height:48px;border:0;background:none}
.is-editorial .company-carousel-footer>span{font-size:9px;letter-spacing:0;white-space:nowrap}
.is-editorial .company-carousel-footer i{margin:0 3px}
.is-editorial .company-dots{flex:1;justify-content:center;gap:0;min-width:0}
.is-editorial .company-dots button,.is-editorial .company-dots button.active{width:44px;min-width:0;max-width:44px;min-height:44px;padding:20px 8px;flex:1}
.is-editorial .company-dots button:before{height:3px}
.is-editorial .company-dots button:not(.active):before{background:#ffffff40}
.is-editorial .company-dots button:hover{background:transparent}
.is-editorial .company-carousel-actions{margin:0;gap:0}
.is-editorial .company-carousel-controls .carousel-playback{width:44px;height:44px;border-radius:10px;background:#ffffff0b}
.is-editorial .company-carousel-footer:has(.company-dots button:nth-child(6))>span{display:none}
.is-editorial.company-timeline{border-radius:16px}
.is-mobile.company-timeline .company-milestones{display:block;padding:16px 20px 6px;overflow:visible}
.is-mobile.company-timeline .company-milestones article{min-width:0;padding:0 0 24px 70px;position:relative;min-height:58px}
.is-mobile.company-timeline .company-milestones article:last-child{padding-bottom:16px}
.is-mobile.company-timeline .company-milestones strong{position:absolute;left:0;top:0;font-size:16px;line-height:24px;letter-spacing:.3px}
.is-mobile.company-timeline .company-milestones article>i{position:absolute;left:55px;top:9px;width:1px;height:100%;margin:0;background:#e0e9f6}
.is-mobile.company-timeline .company-milestones article:last-child>i{height:0}
.is-mobile.company-timeline .company-milestones article>i:before{top:0;left:-3px;width:7px;height:7px;box-shadow:0 0 0 4px #eef3fb}
.is-mobile.company-timeline .company-milestones h3{font-size:12px;line-height:1.9;margin:0;font-weight:550;overflow-wrap:anywhere}
.is-mobile.company-timeline .company-milestones p{font-size:11px;line-height:1.8;margin:5px 0 0;max-width:none;white-space:pre-line}

</style>

<style scoped>

.campus-paddle {
 position:absolute;z-index:3;top:50%;transform:translateY(-50%);display:grid;place-items:center;
 width:clamp(44px,4%,62px);height:clamp(48px,26%,80px);padding:0;border:0;background:transparent;color:#fff;cursor:pointer;
}
.campus-paddle.carousel-previous{left:1%}.campus-paddle.carousel-next{right:1%}
.campus-paddle svg{display:block;height:82%;width:auto;max-width:72%;opacity:.48;filter:drop-shadow(0 1px 2px #0d233f66);pointer-events:none}
.campus-paddle:focus-visible,.carousel-triangles button:focus-visible{outline:2px solid #70baff;outline-offset:-2px;border-radius:3px}
.campus-paddle:focus-visible svg{opacity:1}
@media (hover: hover) {
 .campus-hero:not(:hover) :is(.campus-paddle,.carousel-edge):not(:focus-visible) { opacity: 0; pointer-events: none; }
 .campus-paddle:hover svg { opacity: .9; }
}
@media(prefers-reduced-motion:no-preference){.campus-paddle svg{transition:opacity .18s ease}}
.carousel-triangle-footer{
 position:absolute;z-index:3;left:var(--carousel-marker-left,6.5%);bottom:2px;display:flex;align-items:center;gap:8px;
}
.carousel-triangles{display:flex;align-items:center}
.carousel-triangles button{
 position:relative;display:grid;place-items:center;width:clamp(26px,2.6vw,42px);height:32px;border:0;padding:0;background:transparent;cursor:pointer;
 filter:drop-shadow(0 1px 1px #15203470);
}
.carousel-triangles button::before,.carousel-triangles button::after{
 content:"";grid-area:1/1;width:14px;height:11px;clip-path:polygon(15% 0,100% 0,0 100%);pointer-events:none;
}
.carousel-triangles button::before{width:32px;height:25px;background:#741621;opacity:0}
.carousel-triangles button::after{background:white}
.carousel-triangles button[aria-current="true"]::before{opacity:1}
.carousel-triangles button[aria-current="true"]::after{background:#f01932;transform:translate(-2px,1px) scale(1.48)}
@media(prefers-reduced-motion:no-preference){
 .carousel-triangles button::after{transition:transform .18s ease,background-color .18s ease}
 .carousel-triangles button::before{transition:opacity .18s ease}
}

.carousel-lightning-footer{position:absolute;z-index:2;right:12px;bottom:10px;border-radius:18px;background:rgba(26,46,80,.76);color:#fff}
.carousel-bolts{display:flex;align-items:center;gap:0;padding:0 3px}
.carousel-bolts>button{display:grid;place-items:center;width:28px;height:28px;cursor:pointer;padding:0;border:0;border-radius:50%;background:transparent;color:#e7eefb}
.carousel-bolts svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.55;stroke-linejoin:round;pointer-events:none}
.carousel-bolts .active{color:#ffdb77}.carousel-bolts .active svg{fill:currentColor}
.carousel-bolts button:focus-visible{outline:2px solid white;outline-offset:-2px}
.is-mobile .carousel-lightning-footer{right:8px;bottom:7px}
.is-mobile .carousel-bolts>button{width:30px;height:32px}
</style>
