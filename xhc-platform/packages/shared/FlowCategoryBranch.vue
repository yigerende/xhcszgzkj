<script setup lang="ts">
import {ref} from 'vue'
import {usePagedList} from './usePagedList'
type Category={id:string;name:string;parent_id:string|null;flow_count:number;child_count:number}
const props=withDefaults(defineProps<{parentId?:string;selected:string;q:string;source?:'start'|'inbox';mode?:string}>(),{parentId:'',source:'start',mode:'tasks'})
const emit=defineEmits<{select:[id:string,name:string]}>()
const ready=ref(false),expanded=ref(new Set<string>())
const {rows,page,pageSize,total,busy,error,load}=usePagedList<Category>(()=>ready.value?(props.source==='inbox'?'/flows/inbox-categories':'/flows/start-categories'):'',():Record<string,string>=>({parentId:props.parentId,q:props.q,...(props.source==='inbox'?{mode:props.mode}:{})}))
pageSize.value=50;ready.value=true
function toggle(id:string){const next=new Set(expanded.value);next.has(id)?next.delete(id):next.add(id);expanded.value=next}
</script>
<template><ul class="fc-branch" aria-label="流程分类">
 <li v-for="c in rows" :key="c.id">
  <div class="fc-node" :class="{selected:selected===c.id}">
   <button v-if="c.child_count>0" class="fc-toggle" :aria-label="(expanded.has(c.id)?'收起':'展开')+c.name" :aria-expanded="expanded.has(c.id)" @click="toggle(c.id)">{{expanded.has(c.id)?'⌄':'›'}}</button><span v-else class="fc-spacer"/>
   <button class="fc-label" :title="c.name" :aria-current="selected===c.id?'true':undefined" @click="emit('select',c.id,c.name)"><span>{{c.name}}</span><small>{{c.flow_count}}</small></button>
  </div>
  <FlowCategoryBranch v-if="expanded.has(c.id)" :parent-id="c.id" :selected="selected" :q="q" :source="source" :mode="mode" @select="(id,name)=>emit('select',id,name)"/>
 </li>
 <li v-if="busy" class="fc-state" role="status">加载分类…</li>
 <li v-else-if="error" class="fc-state" role="alert">{{error}} <button @click="load">重试</button></li>
 <li v-else-if="!rows.length&&!parentId" class="fc-state">{{source==='inbox'?'当前没有匹配的流程分类':'暂无可发起的分类'}}</li>
 <li v-if="total>pageSize" class="fc-pages"><button :disabled="page<=1||busy" aria-label="上一页分类" @click="page--;load()">‹</button><span>{{page}} / {{Math.ceil(total/pageSize)}}</span><button :disabled="page*pageSize>=total||busy" aria-label="下一页分类" @click="page++;load()">›</button></li>
</ul></template>
<style scoped>
.fc-branch{list-style:none;margin:0;padding:0}.fc-branch .fc-branch{margin-left:14px;padding-left:6px;border-left:1px solid #e8edf5}.fc-node{display:flex;align-items:center;border-radius:6px;margin:4px 0;min-height:38px}.fc-node:hover{background:#f4f7fb}.fc-node.selected{background:#eaf1fd;color:#365fae}.fc-node button{border:0;background:transparent;color:inherit;cursor:pointer;font:inherit}.fc-toggle,.fc-spacer{width:24px;flex:0 0 24px}.fc-toggle{height:34px;font-size:20px!important}.fc-label{display:flex;align-items:center;gap:8px;flex:1;min-width:0;text-align:left;padding:10px 9px 10px 0;font-size:13px!important}.fc-label>span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fc-label small{font-size:11px;color:#8393ab;font-variant-numeric:tabular-nums}.fc-state{font-size:12px;color:#8393ab;padding:14px 8px;line-height:1.7}.fc-pages{display:flex;align-items:center;justify-content:center;gap:12px;padding:12px;font-size:11px;color:#8090a8}.fc-pages button{background:white;border:1px solid #e1e7f0;border-radius:4px;color:inherit;cursor:pointer}.fc-pages button:disabled{opacity:.4}
</style>
