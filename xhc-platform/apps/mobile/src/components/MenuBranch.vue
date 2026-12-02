<script setup lang="ts">
import {computed} from 'vue'
import type {Menu} from '../../../../packages/shared/auth'
import Icon from '../../../../packages/shared/Icon.vue'
const props=defineProps<{menus:Menu[];parentId:string;includeSelf?:boolean}>()
const children=(id:string)=>props.menus.some(m=>m.parentId===id)
const direct=computed(()=>props.menus.filter(m=>m.parentId===props.parentId))
const leaves=computed(()=>[...(props.includeSelf?props.menus.filter(m=>m.id===props.parentId&&m.path):[]),...direct.value.filter(m=>!children(m.id)||m.pageKey!=='workspace')].filter(m=>m.path))
const branches=computed(()=>direct.value.filter(m=>children(m.id)))
</script>
<template><div class="m-menu-branch"><div v-if="leaves.length" class="m-menu-grid"><router-link v-for="item in leaves" :key="item.id" :to="item.path!"><span class="m-app-icon"><Icon :name="item.icon||'grid'"/></span><span>{{item.name}}</span></router-link></div><details v-for="branch in branches" :key="branch.id" class="m-menu-directory"><summary><Icon :name="branch.icon"/><b>{{branch.name}}</b><Icon name="chevronDown"/></summary><MenuBranch :menus="menus" :parent-id="branch.id"/></details></div></template>
<style scoped>.m-menu-directory{margin-top:10px;border:1px solid #e6ecf5;border-radius:12px;background:#fff;padding:0 12px}.m-menu-directory summary{list-style:none;display:flex;gap:10px;align-items:center;padding:16px 0;color:#506988;font-size:13px;cursor:pointer}.m-menu-directory summary::-webkit-details-marker{display:none}.m-menu-directory summary b{flex:1;font-weight:500}.m-menu-directory summary>.icon{width:17px;height:17px;color:#7990b0}.m-menu-directory :deep(.m-menu-grid){border:0;padding-top:10px}.m-menu-directory[open]>summary>.icon:last-child{transform:rotate(180deg)}</style>
