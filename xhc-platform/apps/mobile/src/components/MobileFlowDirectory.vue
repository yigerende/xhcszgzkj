<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {api} from '../../../../packages/shared/api'
import FlowStartCategoryCard,{type CatalogCategory} from '../../../../packages/shared/FlowStartCategoryCard.vue'
const props=defineProps<{categoryId?:string}>()
const q=ref(''),groups=ref<CatalogCategory[]>([]),error=ref(''),busy=ref(true),retry=ref(0)
function matches(label:string,needle:string){
 const text=label.toLocaleLowerCase()
 let offset=0
 for(const character of needle){const index=text.indexOf(character,offset);if(index<0)return false;offset=index+1}
 return true
}
const ordered=computed(()=>{
 const needle=q.value.trim().toLocaleLowerCase().replace(/\s+/g,'')
 return groups.value.map(group=>!needle||matches(group.path||group.name,needle)?group:{...group,flows:group.flows.filter(f=>matches(f.name,needle))}).filter(group=>group.flows.length).sort((a,b)=>Number(b.id===props.categoryId)-Number(a.id===props.categoryId))
})
function refresh(){retry.value++}
onMounted(()=>window.addEventListener('focus',refresh));onBeforeUnmount(()=>window.removeEventListener('focus',refresh))
watch(retry,(_,__,cleanup)=>{
 const abort=new AbortController()
 const timer=setTimeout(async()=>{
  try{groups.value=await api('/flows/start-directory?'+new URLSearchParams({state:'PUBLISHED'}),{signal:abort.signal})}
  catch(e){if(!abort.signal.aborted)error.value=(e as Error).message}
  finally{if(!abort.signal.aborted)busy.value=false}
 },0)
 busy.value=true;error.value='';cleanup(()=>{clearTimeout(timer);abort.abort()})
},{immediate:true})
</script>
<template><section class="desk-directory"><h1>发起流程</h1><van-search v-model="q" shape="round" placeholder="搜索流程名称或分类" maxlength="100" aria-label="搜索流程"/><p v-if="error" role="alert">{{error}} <button @click="retry++">重试</button></p><van-loading v-else-if="busy" vertical/><div v-else-if="ordered.length" class="directory-groups"><FlowStartCategoryCard v-for="g in ordered" :key="g.id" :group="g" mobile slim/></div><van-empty v-else :description="q?'没有匹配的流程':'暂无可发起的流程'"/></section></template>
<style scoped>.desk-directory h1{font-size:22px;margin:8px 0 12px}.desk-directory :deep(.van-search){padding:0 0 14px;background:transparent}.directory-groups{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}.directory-groups :deep(.fc-card){background:var(--surface,#fff);border:1px solid var(--line,#dae3ee);border-radius:14px}.directory-groups :deep(.fc-card header){background:var(--soft,#f4f7fb)}.directory-groups :deep(.fc-card h3),.directory-groups :deep(.fc-card a){color:var(--text,#304561)}</style>
