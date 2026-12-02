<script setup lang="ts">
import PageBar from "../../../../packages/shared/PageBar.vue"
import {pageQuery} from "../../../../packages/shared/pagination"
const page=ref(1),pageSize=ref(10),total=ref(0),q=ref('')
import {ref,onMounted,computed,watch} from 'vue'
import {api} from '../../../../packages/shared/api'
import AccessRules from './AccessRules.vue'
const props=defineProps<{menus?:boolean;initialResourceId?:string;prefix?:string;heading?:string}>()
const editor=ref<InstanceType<typeof AccessRules>>()
async function canLeave(){return await editor.value?.canLeave()??true}
async function select(id:string){if(id!==selected.value&&await canLeave())selected.value=id}
defineExpose({canLeave})
const resources=ref<any[]>([]),options=ref<any>({}),selected=ref(props.initialResourceId||''),error=ref('')
const filtered=computed(()=>resources.value.filter(r=>props.menus?r.kind!=='FUNCTION':r.kind==='FUNCTION'))
const tree=computed(()=>{
  if(!props.menus)return filtered.value.map(r=>({...r,children:[]}))
  const build=(parent:string|null):any[]=>filtered.value.filter(r=>r.parentId===parent).map(r=>({...r,children:build(r.id)}));return build(null)
})
async function load(){error.value='';try{const [result,opts]=await Promise.all([api((props.menus?'/admin/menus/page':'/admin/lists/resources')+'?'+pageQuery(page.value,pageSize.value,{q:q.value,prefix:props.prefix||''})),api('/admin/access/options')]);resources.value=[...(result.ancestors||[]),...result.items];total.value=result.total;options.value=opts;if(!selected.value)selected.value=result.items[0]?.id||''}catch(e){error.value=(e as Error).message}}

watch(()=>props.prefix,()=>{page.value=1;selected.value=props.initialResourceId||'';void load()})
onMounted(load)
</script>
<template><el-alert v-if="error" type="error" :title="error" :closable="false"/><div class="access-workspace"><section class="panel access-tree"><h3>{{heading||(menus?'前台导航结构':'功能授权目录')}}</h3><el-input v-model="q" placeholder="搜索权限资源" clearable @input="page=1;load()"/><el-tree v-if="tree.length" :data="tree" node-key="id" :current-node-key="selected" :props="{label:'name'}" highlight-current default-expand-all :expand-on-click-node="false" @node-click="(node:any)=>select(node.id)"/><PageBar v-model:page="page" v-model:page-size="pageSize" :total="total" @change="load"/><div class="muted" style="padding:15px 10px;line-height:1.9">{{menus?'顶部菜单与下属左侧菜单分别授权；子菜单需同时通过上级规则。':'选择一项功能，配置可使用的员工范围与等级要求。'}}</div></section><AccessRules ref="editor" v-if="selected" :key="selected" :resource-id="selected" :options="options" @saved="load"/></div></template>
