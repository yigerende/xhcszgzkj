<script setup lang="ts">
import {useRoute} from 'vue-router'
import {showConfirmDialog} from 'vant'
import FlowInbox from '../../../../packages/shared/FlowInbox.vue'
import {useAuth} from '../../../../packages/shared/auth'
const auth=useAuth(),route=useRoute()
async function confirmFlow(message:string){try{await showConfirmDialog({title:'操作确认',message});return true}catch{return false}}
</script>
<template><FlowInbox v-if="route.path==='/requests/handled'?auth.can('workflow:handled'):route.path==='/requests/tasks'?auth.can('workflow:tasks'):auth.can('workflow:read')" :tasks="route.path==='/requests/tasks'" :handled="route.path==='/requests/handled'" mobile :confirm="confirmFlow"/></template>
