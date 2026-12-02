<script setup lang="ts">
import {computed} from 'vue'
import {useRoute} from 'vue-router'
import {useAuth} from '../../../../packages/shared/auth'
import {portalUrl} from '../../../../packages/shared/catalog'
import Icon from '../../../../packages/shared/Icon.vue'
const route=useRoute(),auth=useAuth()
const menu=computed(()=>auth.user?.menus.find(m=>m.path===route.path))
const desktop=computed(()=>portalUrl.value?portalUrl.value+route.fullPath:'')
</script>
<template><div class="m-page-title"><h1>{{menu?.name||'管理工作区'}}</h1></div><section class="m-pending"><span class="m-app-icon"><Icon name="settings"/></span><h2>此管理页面采用电脑布局</h2><p>建议在电脑员工门户中打开，便于操作配置表格和设计器。当前授权入口已保留。</p><a v-if="desktop" class="m-management-open" :href="desktop" target="_blank" rel="noopener">打开电脑布局 ↗</a></section></template>
<style scoped>.m-management-open{display:inline-block;margin-top:18px;color:#3268d8;font-weight:600}</style>
