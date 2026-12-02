<script setup lang="ts">
import {ref,computed,onMounted} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useAuth} from '../../../../packages/shared/auth'
import {useMenuAccess} from '../../../../packages/shared/access'
import {applications} from '../../../../packages/shared/catalog'
import Icon from '../../../../packages/shared/Icon.vue'
const auth=useAuth(),route=useRoute(),router=useRouter(),query=ref(''),selected=ref<typeof applications[number]|null>(null)
const {menus,target}=useMenuAccess()
const cards=computed(()=>{
 const configured=menus.value.filter(m=>m.parentId==='menu:applications'&&(!m.displayArea||m.displayArea==='NAVIGATION'))
 const byPath=new Map(applications.filter(app=>app.path!=='/applications').map(app=>[app.path,app]))
 const folders=configured.flatMap(menu=>{
  const children=menus.value.filter(m=>m.parentId===menu.id&&(!m.displayArea||m.displayArea==='NAVIGATION'))
  if(!children.length)return []
  const path=target(menu.id)
  if(!auth.canPath(path)||path==='/no-access')return []
  const existing=byPath.get(path)
  return [{id:existing?.id||menu.id,name:menu.name,path,icon:menu.icon||'grid',color:existing?.color||'indigo',
   description:existing?.description||children.slice(0,4).map(m=>m.name).join('、'),ready:existing?.ready??true}]
 })
 const folderIds=new Set(folders.map(app=>app.id))
 return [...folders,...applications.filter(app=>!folderIds.has(app.id)&&auth.canPath(app.path))]
})
const filtered=computed(()=>cards.value.filter(a=>(a.name+a.description).includes(query.value)))
function open(app:typeof applications[number]){if(app.path!=='/applications')router.push(app.path);else selected.value=app}
onMounted(()=>{if(route.query.app)selected.value=applications.find(a=>a.id===route.query.app)||null})
</script>
<template><div class="ep-page-head"><div><h1>应用中心</h1></div></div><section class="panel"><div class="toolbar"><el-input v-model="query" placeholder="搜索应用" clearable style="width:230px"/></div><div class="ep-app-cards"><button v-for="app in filtered" :key="app.id" @click="open(app)"><span class="ep-app-icon" :class="app.color"><Icon :name="app.icon"/></span><h3>{{app.name}}</h3><p>{{app.description}}</p><span class="ep-widget-status">{{app.ready?'已接通':app.id==='assistant'?'执行服务待接入':'待建设'}}</span></button></div><div v-if="!filtered.length" class="ep-empty">没有匹配的应用</div></section><el-dialog :model-value="!!selected" :title="selected?.name" width="min(460px,92vw)" @close="selected=null"><div class="ep-empty"><Icon :name="selected?.icon||'grid'"/><b>应用尚未开放</b><p>{{selected?.description}}</p></div></el-dialog></template>
