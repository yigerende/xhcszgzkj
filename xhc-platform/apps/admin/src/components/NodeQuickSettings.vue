<script setup lang="ts">
import {ref,watch} from 'vue'
import type {FlowNode,FlowDefinition,FlowOptions} from '../../../../packages/shared/flow-api'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import ApproverPolicyEditor from './ApproverPolicyEditor.vue'
import NodeActionsEditor from './NodeActionsEditor.vue'
import NodeAssignmentsEditor from './NodeAssignmentsEditor.vue'
import NodeOpinionEditor from './NodeOpinionEditor.vue'
const open=defineModel<boolean>({required:true}),props=defineProps<{node?:FlowNode;section:string;schema:ModelSchema;definition:FlowDefinition;options?:FlowOptions}>(),emit=defineEmits<{apply:[node:FlowNode,sync:boolean]}>()
const approvers=ref<InstanceType<typeof ApproverPolicyEditor>>()
function apply(){if(props.section==='approver'&&approvers.value?.flushPending()===false)return;if(draft.value)emit('apply',draft.value,sync.value);open.value=false}
const draft=ref<FlowNode>(),sync=ref(false)
watch(open,value=>{if(value&&props.node){draft.value=JSON.parse(JSON.stringify(props.node));if(draft.value?.id==='napplication'&&!draft.value.approverPolicy&&draft.value.approver.type==='APPLICANT')draft.value.approver={type:'EVERYONE',id:'',includeDescendants:false};sync.value=false}},{immediate:true})
const titles:Record<string,string>={before:'节点前设置',after:'节点后设置',approver:'操作人设置',opinion:'签字意见设置'}
</script>
<template><el-dialog class="node-quick-dialog" v-model="open" :title="(titles[section]||'节点设置')+' · '+(node?.name||'')" width="min(900px,95vw)" :close-on-click-modal="false" destroy-on-close><template v-if="draft"><template v-if="section==='before'||section==='after'"><NodeAssignmentsEditor v-model="draft" :schema="schema" :phase="section"/><NodeActionsEditor v-model="draft" :definition="definition" :phase="section"/></template><template v-else-if="section==='approver'"><p v-if="draft.id==='napplication'">配置哪些人员可以发起申请；默认所有人，命中任一操作组即可，仍须具备流程和表单权限。</p><p v-else-if="draft.id==='narchive'">默认发起人可查看归档单据，可增加或调整操作组。流程仍自动归档，查看还须满足模型和数据权限。</p><ApproverPolicyEditor ref="approvers" v-if="options" v-model="draft" :options="options" :schema="schema" :definition="definition"/></template><NodeOpinionEditor v-else v-model="draft" v-model:sync="sync" :definition="definition"/></template><template #footer><span class="quick-note">应用到当前草稿，保存并发布后生效。</span><el-button @click="open=false">取消</el-button><el-button type="primary" @click="apply">应用设置</el-button></template></el-dialog></template>
<style scoped>:global(.node-quick-dialog){display:flex;flex-direction:column;max-height:90vh;margin:5vh auto!important}:global(.node-quick-dialog .el-dialog__body){overflow:auto;min-height:0}:global(.node-quick-dialog .el-dialog__footer){flex-shrink:0;border-top:1px solid var(--el-border-color-light,#e3ebf5);padding-top:16px}.quick-note{float:left;font-size:11px;color:#889bb5;line-height:32px}</style>
