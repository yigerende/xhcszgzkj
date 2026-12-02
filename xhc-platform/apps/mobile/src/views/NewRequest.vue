<script setup lang="ts">
import {computed} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {showConfirmDialog} from 'vant'
import WorkbenchDock from '../components/WorkbenchDock.vue'
import MobileFlowDirectory from '../components/MobileFlowDirectory.vue'
import FlowDraftPreview from '../../../../packages/shared/FlowDraftPreview.vue'
import FlowStart from '../../../../packages/shared/FlowStart.vue'
import {useAuth} from '../../../../packages/shared/auth'
import {currentDesk,defaultDesk} from '../workbench'
const route=useRoute(),router=useRouter(),auth=useAuth()
const flow=computed(()=>String(route.query.flow||''))
const desk=computed(()=>auth.user&&(currentDesk(auth.user)||defaultDesk(auth.user)))
async function confirmFlow(message:string){try{await showConfirmDialog({title:'操作确认',message});return true}catch{return false}}
async function close(){const previous=router.options.history.state.back;if(typeof previous==='string'&&previous.startsWith('/modules/'))router.back();else await router.replace('/requests/new')}
</script>
<template><div v-if="!flow" class="standalone-directory"><MobileFlowDirectory :category-id="desk?.categoryId"/><WorkbenchDock v-if="desk" :app="desk" view="start" :drawer="false" @select="(view)=>view!=='start'&&desk&&router.push({path:desk.path,query:view==='home'?{}:{view}})"/></div><FlowDraftPreview v-else-if="route.query.preview==='draft'" :key="flow" :workflow-id="flow" mobile/><FlowStart v-else :key="flow" :workflow-id="flow" mobile :confirm="confirmFlow" @close="close" @done="(id:string)=>router.push({path:'/requests',query:{run:id}})"/></template>
<style scoped>.standalone-directory{padding-bottom:calc(78px + env(safe-area-inset-bottom))}</style>
