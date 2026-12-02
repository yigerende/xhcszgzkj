<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue'
import {useRouter} from 'vue-router'
import {api,formatDate} from '../../../../packages/shared/api'
import {approvalText} from '../../../../packages/shared/flow-api'
import {useAuth,type MobileApplication} from '../../../../packages/shared/auth'
const props=defineProps<{app:MobileApplication;tasks?:boolean}>(),auth=useAuth(),router=useRouter()
const filters=computed(()=>[
 {id:'mine',name:'我发起的',allowed:auth.canPath('/requests')},
 {id:'handled',name:'我办理的',allowed:auth.canPath('/requests/handled')},
 {id:'draft',name:'草稿',allowed:auth.canPath('/requests/new')&&auth.can('records:read')},
 {id:'business',name:'业务单据',allowed:true}
].filter(f=>f.allowed))
const selected=ref(''),mode=computed(()=>props.tasks?'tasks':filters.value.find(f=>f.id===selected.value)?.id||filters.value[0]?.id||'')
const search=ref(''),rows=ref<any[]>([]),busy=ref(false),more=ref(false),error=ref('')
let page=1,cursor='',controller:AbortController|undefined
async function fetchRows(reset:boolean){
 controller?.abort();const request=new AbortController();controller=request
 if(reset){page=1;cursor='';rows.value=[];more.value=false}
 busy.value=true;error.value=''
 try{
  if(!mode.value)return
  const params=new URLSearchParams({q:search.value.trim(),page:String(page),pageSize:'20'})
  let path='/flows/inbox'
  if(mode.value==='business'){
   path='/mobile-applications/'+encodeURIComponent(props.app.id)+'/business-history'
   if(cursor)params.set('cursor',cursor)
  }else{
   if(props.app.categoryId)params.set('categoryId',props.app.categoryId)
   if(mode.value==='draft')path='/flows/drafts';else params.set('mode',mode.value)
  }
  let r=await api(path+'?'+params,{signal:request.signal})
  while(mode.value==='business'&&r.cursor&&!r.items.length&&!request.signal.aborted){
   params.set('cursor',r.cursor);r=await api(path+'?'+params,{signal:request.signal})
  }
  if(request.signal.aborted)return
  rows.value=[...rows.value,...r.items];cursor=r.cursor||''
  more.value=mode.value==='business'?!!cursor:page*20<r.total;page++
 }catch(e){if(!request.signal.aborted)error.value=(e as Error).message}
 finally{if(!request.signal.aborted)busy.value=false}
}
watch([mode,search,()=>props.app.id],(_,old,cleanup)=>{
 controller?.abort();rows.value=[];more.value=false;busy.value=true
 const timer=setTimeout(()=>fetchRows(true),old?.length?140:0);cleanup(()=>clearTimeout(timer))
},{immediate:true})
onBeforeUnmount(()=>controller?.abort())
function open(r:any){
 switch(mode.value){
  case 'business':return router.push({path:r.path,query:{record:r.id}})
  case 'draft':return router.push({path:'/requests/new',query:{flow:r.workflow_id,draft:r.record_id}})
  case 'handled':return router.push({path:'/requests/handled',query:{decision:r.decisionId}})
  case 'tasks':return router.push({path:'/requests/tasks',query:{run:r.id,task:r.taskId}})
  default:return router.push({path:'/requests',query:{run:r.id}})
 }
}
</script>
<template><section class="desk-personal"><h2>{{tasks?'待我审批':'我的记录'}}</h2><div v-if="!tasks" class="history-filters" aria-label="记录类型"><button v-for="f in filters" :key="f.id" :class="{active:mode===f.id}" :aria-pressed="mode===f.id" @click="selected=f.id">{{f.name}}</button></div><van-search v-model="search" :placeholder="tasks?'搜索待办流程':'搜索名称或单号'" maxlength="100" shape="round"/><div class="history-list"><button v-for="r in rows" :key="r.decisionId||r.taskId||r.record_id+'-'+r.id" @click="open(r)"><span><b>{{r.name}}</b><em>{{r.nodeName||r.sourceName||r.record_number||r.number}}</em></span><span><i>{{mode==='draft'?'草稿':approvalText(r.status)}}</i><small>{{formatDate(r.handled_at||r.updated_at||r.created_at)}}</small></span></button></div><p v-if="error" role="alert">{{error}} <button @click="fetchRows(!rows.length)">重试</button></p><van-loading v-else-if="busy" vertical/><van-empty v-else-if="!rows.length&&!more" image-size="64" :description="tasks?'当前没有待审批事项':'暂无符合条件的记录'"/><button v-if="more&&!busy&&!error" class="history-more" @click="fetchRows(false)">查看更多</button></section></template>
<style scoped>.desk-personal{min-width:0}.desk-personal h2{margin:8px 0 13px;font-size:21px}.history-filters{display:flex;gap:5px;flex-wrap:wrap}.history-filters button,.history-more{border:0;border-radius:10px;background:var(--surface,#fff);color:var(--muted,#677a92);min-height:42px;padding:0 11px;font:inherit;font-size:13px}.history-filters .active{color:var(--primary,#336bd0);background:var(--soft,#eaf1fd);font-weight:650}.desk-personal :deep(.van-search){padding:12px 0;background:transparent}.history-list{border-radius:14px;overflow:hidden}.history-list button{width:100%;display:flex;justify-content:space-between;align-items:center;gap:10px;padding:13px 12px;border:0;border-bottom:1px solid var(--line,#dae2ed);color:var(--text,#253b53);background:var(--surface,#fff);font:inherit;text-align:left}.history-list span{display:grid;gap:5px;min-width:0}.history-list span:last-child{text-align:right;flex-shrink:0}.history-list b{font-size:14px;overflow-wrap:anywhere}.history-list em,.history-list small,.history-list i{font-size:11px;color:var(--muted,#687b92);font-style:normal}.history-list i{color:var(--primary,#376ccd)}.history-more{display:block;margin:12px auto}</style>
