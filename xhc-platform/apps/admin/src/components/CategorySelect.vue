<script setup lang="ts">
import {ref,watch,onBeforeUnmount} from 'vue'
import {api} from '../../../../packages/shared/api'
const props=defineProps<{kind:'models'|'flows'|'portals'|'documents';modelValue:string;revision?:number;clearable?:boolean;excludeId?:string;placeholder?:string}>()
const emit=defineEmits<{'update:modelValue':[string]}>()
const rows=ref<any[]>([]),selected=ref<any>(),q=ref(''),page=ref(1),total=ref(0),busy=ref(false),error=ref('')
let sequence=0,controller:AbortController|undefined
async function load(more=false){const n=++sequence;controller?.abort();controller=new AbortController();busy.value=true;error.value='';if(!more)page.value=1;try{const r=await api('/admin/engine-categories/'+props.kind+'?'+new URLSearchParams({q:q.value,page:String(page.value),pageSize:'50',...(props.excludeId?{excludeId:props.excludeId}:{})}),{signal:controller.signal});if(n!==sequence)return;rows.value=more?[...rows.value,...r.items]:r.items;total.value=r.total}catch(e){if(n===sequence)error.value=(e as Error).message}finally{if(n===sequence)busy.value=false}}
function search(value:string){q.value=value;void load()}
async function current(){const id=props.modelValue;if(!id){selected.value=undefined;return}try{const row=rows.value.find(r=>r.id===id)||await api('/admin/engine-categories/'+props.kind+'/'+id);if(id===props.modelValue)selected.value=row}catch(e){if(id===props.modelValue){selected.value=undefined;error.value=(e as Error).message}}}
watch(()=>[props.kind,props.revision,props.excludeId],()=>{void load();void current()},{immediate:true})
watch(()=>props.modelValue,current)
onBeforeUnmount(()=>{sequence++;controller?.abort()})
</script>
<template><div class="category-select"><el-select :model-value="modelValue||undefined" :clearable="clearable" filterable remote :remote-method="search" :loading="busy" :placeholder="placeholder||(clearable?'全部分类':'请选择分类')" aria-label="所属分类" @update:model-value="emit('update:modelValue',$event||'')"><el-option v-if="selected&&!rows.some(r=>r.id===selected.id)" :value="selected.id" :label="selected.name"/><el-option v-for="row in rows" :key="row.id" :value="row.id" :label="row.path||row.name"><span>{{row.path||row.name}}</span><small class="category-count">{{row.item_count}} 项</small></el-option><template #empty><div class="category-empty">{{error||'暂无匹配分类，请先在分类管理中创建'}}</div></template><template #footer><el-button v-if="rows.length<total" text :loading="busy" @click="page++;load(true)">加载更多（{{rows.length}} / {{total}}）</el-button><small v-else>可输入名称查找分类</small></template></el-select><small v-if="error" class="category-error">{{error}}</small></div></template>
<style scoped>.category-select{width:100%}.category-select .el-select{width:100%}.category-count{float:right;color:#97a3b5;margin-left:15px}.category-empty{padding:18px;text-align:center;color:#8a98ab;font-size:12px}.category-error{color:#c45656}</style>
