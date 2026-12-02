<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import {useAuth} from './auth'
import Icon from './Icon.vue'
import {api} from './api'
import {usePersonalPins} from './usePersonalPins'
import FlowStartCategoryCard,{type CatalogCategory} from './FlowStartCategoryCard.vue'
defineProps<{mobile?:boolean}>()
const pins=usePersonalPins(ref('workflow:catalog'))
const auth=useAuth(),q=ref(''),state=ref('PUBLISHED')
const groups=ref<CatalogCategory[]>([]),busy=ref(true),error=ref('')
const refreshKey=ref(0)
function refresh(){ refreshKey.value++ }

watch([q,state,refreshKey], ([search,filter],previous,onCleanup)=>{
 const controller=new AbortController()
 const query=new URLSearchParams({q:search,state:filter})
 let timer:ReturnType<typeof setTimeout>|undefined
 onCleanup(()=>{controller.abort();clearTimeout(timer)})
 async function load(){
  try{
   const result=await api<CatalogCategory[]>('/flows/start-directory?'+query,{signal:controller.signal})
   if(!controller.signal.aborted)groups.value=result
  }catch(e){
   if(!controller.signal.aborted){groups.value=[];error.value=(e as Error).message}
  }finally{
   if(!controller.signal.aborted)busy.value=false
  }
 }
 error.value=''
 busy.value=true
 if(previous.length && search!==previous[0])timer=setTimeout(load,200)
 else void load()
},{immediate:true})
onMounted(()=>window.addEventListener('focus',refresh))
onBeforeUnmount(()=>window.removeEventListener('focus',refresh))
</script>
<template><section class="fc-catalog" :class="{mobile}" aria-label="发起申请目录">
 <div class="fc-main"><p v-if="pins.error.value" role="alert">{{pins.error.value}}</p><div class="fc-toolbar"><nav v-if="auth.can('flows:read')" class="fc-state" aria-label="流程发布状态"><button v-for="s in [{key:'ALL',name:'全部流程'},{key:'PUBLISHED',name:'可发起'},{key:'DRAFT',name:'待配置预览'}]" :key="s.key" :class="{active:state===s.key}" :aria-pressed="state===s.key" @click="state=s.key">{{s.name}}</button></nav><h2 v-else>可发起流程</h2><div class="fc-search"><label><Icon name="search"/><input v-model="q" type="search" maxlength="160" aria-label="搜索流程或分类" placeholder="搜索流程名称 / 分类"/></label><button type="button" aria-label="刷新流程目录" title="刷新目录" @click="refresh"><Icon name="refresh"/></button></div></div>
 <div v-if="error" class="fc-empty" role="alert"><h3>暂时无法加载流程</h3><p>{{error}}</p><button @click="refresh">重新加载</button></div>
 <div v-else-if="busy" class="fc-grid" aria-busy="true" role="status" aria-label="正在加载流程"><div v-for="i in 4" :key="i" class="fc-skeleton"><i/><i/><i/></div></div>
 <div v-else-if="!groups.length" class="fc-empty"><Icon name="layers"/><h3>{{q?'没有找到匹配的流程':'暂无符合条件的流程'}}</h3><p>{{q?'试试其他名称，或清空搜索条件。':'流程按后台分类和当前账号权限显示。'}}</p><button v-if="q||state!=='ALL'" @click="q='';state='ALL'">查看全部流程</button></div>
 <div v-else class="fc-grid"><FlowStartCategoryCard v-for="group in groups" :key="group.id" :group="group" :mobile="mobile" :favorites="pins.favorites.value" :pins-ready="pins.ready.value" @favorite="pins.toggle"/></div>
 </div>
</section></template>
<style scoped>
.fc-catalog{margin:14px 0;color:#425675;min-width:0}.fc-catalog .icon{height:16px;width:16px;flex-shrink:0}.fc-main{min-width:0}.fc-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;min-height:36px}.fc-toolbar h2{font-size:14px;margin:0;color:#304766;font-weight:600}
.fc-state{display:flex;align-items:center;gap:4px;flex-wrap:wrap}.fc-state button{border:1px solid transparent;border-radius:5px;background:transparent;padding:8px 12px;font:inherit;font-size:12px;color:#7c8fa9;cursor:pointer}.fc-state button.active{background:#eaf0fc;color:#4264bd;border-color:#dce5f7}.fc-state button:focus-visible{outline:2px solid #789bd4;outline-offset:2px}
.fc-search{display:flex;align-items:center;gap:8px}.fc-search label{display:flex;align-items:center;gap:8px;background:#fff;border:1px solid #dce5ef;padding:8px 10px;border-radius:6px;color:#99a8bc}.fc-search input{border:0;outline:0;background:transparent;color:#425675;font:inherit;font-size:12px;width:210px}.fc-search label:focus-within{border-color:#7a9bd2;box-shadow:0 0 0 3px #eaf1fd}.fc-search>button{display:grid;place-items:center;width:34px;height:34px;background:white;border:1px solid #dce5ef;border-radius:6px;color:#6983a7;cursor:pointer}
/* Each complete category flows down its column, so short cards leave no empty grid rows. */
.fc-grid{columns:280px 4;column-gap:14px}.fc-grid>:deep(.fc-card),.fc-skeleton{display:inline-block;vertical-align:top;width:100%;box-sizing:border-box;break-inside:avoid-column;margin:0 0 14px}.fc-grid>:nth-child(6n+1){--category-accent:#477be0}.fc-grid>:nth-child(6n+2){--category-accent:#4b9d9e}.fc-grid>:nth-child(6n+3){--category-accent:#8e79ca}.fc-grid>:nth-child(6n+4){--category-accent:#ce9c48}.fc-grid>:nth-child(6n+5){--category-accent:#659773}.fc-grid>:nth-child(6n){--category-accent:#c57e89}
.fc-skeleton{height:170px;background:#fff;border:1px solid #e4eaf3;border-radius:8px;padding:18px}.fc-skeleton i{display:block;height:12px;margin-bottom:20px;background:#f0f4fa;border-radius:4px;width:70%}.fc-skeleton i:first-child{width:42%;height:20px;margin-bottom:24px}.fc-empty{border:1px dashed #dce5ef;border-radius:8px;background:#fff;padding:45px 24px;text-align:center;min-height:200px}.fc-empty>.icon{width:30px;height:30px;color:#a9bcd5}.fc-empty h3{font-size:15px;font-weight:500}.fc-empty p{font-size:12px;color:#8b9cb2;line-height:1.8}.fc-empty button{margin-top:12px;border:1px solid #dce5ef;background:white;padding:9px 16px;color:#4e76b7;border-radius:6px;cursor:pointer}
.mobile.fc-catalog{margin:12px 0}.mobile .fc-toolbar{flex-wrap:wrap;gap:10px}.mobile .fc-state button{min-height:44px}.mobile .fc-search{width:100%}.mobile .fc-search label{flex:1;min-width:0;min-height:44px;box-sizing:border-box}.mobile .fc-search input{min-width:0;width:100%;font-size:16px}.mobile .fc-search>button{height:44px;width:44px}.mobile .fc-grid{columns:1}@media(max-width:900px){.fc-toolbar{flex-wrap:wrap}.fc-search input{width:180px}}
</style>
