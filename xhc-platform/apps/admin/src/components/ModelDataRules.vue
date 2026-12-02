<script setup lang="ts">
import {computed} from 'vue'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import ModelConstraintsEditor from './ModelConstraintsEditor.vue'
import ModelAlertsEditor from './ModelAlertsEditor.vue'
import EntryMappingsEditor from './EntryMappingsEditor.vue'
const props=defineProps<{schema:ModelSchema;modelId:string;disabled?:boolean}>()
const entry=computed({get:()=>props.schema.workspace?.entryReference||'',set:(value:string)=>{
 props.schema.workspace??={views:[],relations:[],metrics:[]}
 delete props.schema.workspace.entryMappings
 if(value)props.schema.workspace.entryReference=value;else delete props.schema.workspace.entryReference
}})
</script>
<template><section><h2>数据规则与关联带值</h2><p class="note">这里维护记录级的数据一致性、来源映射和数据预警。审批节点、审批人、节点前后动作及节点专属表单在流程管理配置。</p>
 <el-form label-position="top" :disabled="disabled"><el-form-item label="关联来源字段（从来源详情创建记录并带值）"><el-select v-model="entry" clearable style="width:400px;max-width:100%"><el-option v-for="f in schema.fields.filter(f=>f.type==='reference')" :key="f.key" :value="f.key" :label="f.label"/></el-select></el-form-item></el-form>
 <EntryMappingsEditor v-if="entry" :schema="schema" :disabled="disabled"/>
 <ModelConstraintsEditor :schema="schema" :disabled="disabled"/>
 <ModelAlertsEditor :schema="schema" :model-id="modelId" :disabled="disabled"/>
 </section></template>
<style scoped>.note{font-size:12px;line-height:1.9;color:#8294ad}h2{font-size:18px}</style>
