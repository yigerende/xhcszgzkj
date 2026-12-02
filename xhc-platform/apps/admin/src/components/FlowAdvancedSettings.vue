<script setup lang="ts">
import {ref} from 'vue'
import type {FlowDefinition} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import FlowFormLogicEditor from './FlowFormLogicEditor.vue'
import FlowFeatureSettings from './FlowFeatureSettings.vue'
import FlowAutomationSettings from './FlowAutomationSettings.vue'
const definition=defineModel<FlowDefinition>({required:true}),props=defineProps<{schema:ModelSchema;disabled?:boolean}>(),tab=ref('features'),logicVisited=ref(false)
function select(id:string){tab.value=id;if(id==='rules'||id==='dataLinks')logicVisited.value=true}
</script>
<template><section class="flow-advanced"><nav aria-label="流程高级设置"><button v-for="item in [{id:'features',name:'功能管理'},{id:'rules',name:'条件联动'},{id:'dataLinks',name:'数据联动'},{id:'subflow',name:'子流程'},{id:'data',name:'流程转数据'}]" :key="item.id" :class="{active:tab===item.id}" @click="select(item.id)">{{item.name}}</button></nav><main><FlowFeatureSettings v-if="tab==='features'" v-model="definition"/><FlowFormLogicEditor v-if="logicVisited" v-show="tab==='rules'||tab==='dataLinks'" :definition="definition" :schema="props.schema" :kind="tab==='dataLinks'?'dataLinks':'rules'" :disabled="props.disabled" @apply="definition.formLogic=$event"/><FlowAutomationSettings v-if="tab==='subflow'||tab==='data'" v-model="definition" :kind="tab==='subflow'?'subflow':'data'"/></main></section></template>
<style scoped>.flow-advanced{background:var(--el-bg-color);min-height:600px}nav{display:flex;gap:26px;border-bottom:1px solid var(--el-border-color-light);padding:0 24px;background:var(--el-fill-color-lighter)}nav button{padding:16px 0;font-size:12px;color:var(--el-text-color-secondary);border-bottom:2px solid transparent;cursor:pointer}nav button.active{color:var(--el-color-primary);border-color:var(--el-color-primary)}main{padding:24px}.logic-entry h3{font-size:15px}.logic-entry p{font-size:12px;color:var(--el-text-color-secondary);line-height:1.8;margin-bottom:20px}</style>
