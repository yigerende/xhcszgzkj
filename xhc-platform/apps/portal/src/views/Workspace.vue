<script setup lang="ts">
import {rootMenu,menuDescendants} from '../../../../packages/shared/menu-tree'
import {computed} from 'vue'
import {systemThemeSuite} from '../../../../packages/shared/system-theme'
import {useRoute} from 'vue-router'
import {useAuth} from '../../../../packages/shared/auth'
import Icon from '../../../../packages/shared/Icon.vue'
const auth=useAuth(),route=useRoute()
const current=computed(()=>auth.user?.menus.find(m=>m.path===route.path))
const moduleId=computed(()=>rootMenu(auth.user?.menus||[],current.value?.id)?.id)
const parent=computed(()=>auth.user?.menus.find(m=>m.id===moduleId.value))
const entries=computed(()=>menuDescendants(auth.user?.menus||[],current.value?.id||moduleId.value||'').filter(m=>m.path))
</script>
<template><div class="ep-page-head"><div><h1>{{current?.name}}</h1><p v-if="current?.description">{{current.description}}</p></div><el-tag effect="plain">{{parent?.name}}</el-tag></div><section class="panel"><header class="ep-card-head"><h2>工作入口</h2><span class="muted">{{entries.length}} 个可用入口</span></header><div v-if="entries.length" class="ep-app-cards" :class="{'workspace-entry-grid':systemThemeSuite==='operations'}"><router-link v-for="entry in entries" :key="entry.id" :to="entry.path!" class="menu-workspace-entry"><span class="ep-app-icon blue"><Icon :name="entry.icon"/></span><h3>{{entry.name}}</h3><p v-if="entry.description">{{entry.description}}</p></router-link></div><el-empty v-else description="当前栏目暂无其他工作入口，可由管理员继续配置菜单。"/></section></template>
