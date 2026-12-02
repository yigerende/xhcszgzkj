<script setup lang="ts">
import {computed} from 'vue'
import {useRoute,type RouteLocationRaw} from 'vue-router'
import {managementPath} from './management'
import {useAuth} from './auth'
const props=defineProps<{to:RouteLocationRaw}>(),route=useRoute(),auth=useAuth()
const target=computed(()=>!route.meta.management?props.to:typeof props.to==='string'?managementPath(props.to):{...props.to,path:managementPath('path' in props.to?props.to.path||'':'')})
const allowed=computed(()=>!route.meta.management||auth.canPath(typeof target.value==='string'?target.value:('path' in target.value?target.value.path||'':'')))
</script>
<template><router-link v-if="allowed" :to="target"><slot/></router-link><span v-else class="management-unavailable" title="此功能尚未挂载或未授权"><slot/></span></template>
<style scoped>.management-unavailable{color:var(--el-text-color-secondary);cursor:default;opacity:.65}</style>
