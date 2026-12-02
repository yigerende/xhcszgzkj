<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
import {api} from './api'
import type {ModelSchema,RecordData} from './model-api'
import WorkflowDocument,{type DocumentTab} from './WorkflowDocument.vue'
import FlowRoutePreview from './FlowRoutePreview.vue'
import ModelFields from './ModelFields.vue'
import Icon from './Icon.vue'
const props=defineProps<{workflowId:string;mobile?:boolean}>()
const draft=ref<{id:string;name:string;schema:ModelSchema;graph:unknown}>(),data=ref<RecordData>({}),tab=ref<DocumentTab>('form'),error=ref(''),busy=ref(true),controller=new AbortController()
onMounted(async()=>{try{draft.value=await api('/flows/'+encodeURIComponent(props.workflowId)+'/draft-preview',{signal:controller.signal})}catch(e){if(!controller.signal.aborted)error.value=(e as Error).message}finally{busy.value=false}})
onBeforeUnmount(()=>controller.abort())
</script>
<template><WorkflowDocument :title="draft?.name||'流程预览'" subtitle="待配置流程 · 仅预览表单与流程图" status="待配置" :mobile="mobile" v-model="tab">
 <p v-if="error" class="preview-notice error" role="alert">{{error}}</p><p v-else-if="busy" class="preview-notice" role="status">正在加载流程预览…</p>
 <template v-else-if="draft"><p class="preview-notice">该流程尚未发布，当前仅供查看。配置完成并发布后，即可发起申请。</p>
 <section v-show="tab==='form'" id="workflow-panel-form" class="wd-paper" role="tabpanel" aria-labelledby="workflow-tab-form"><header class="wd-paper-heading"><h2>{{draft.name}}</h2><p>申请节点表单预览</p></header><ModelFields continuous v-model="data" :schema="draft.schema" :mobile="mobile" disabled read-only/></section>
 <section v-if="tab==='route'" id="workflow-panel-route" class="wd-paper draft-route" role="tabpanel" aria-labelledby="workflow-tab-route"><FlowRoutePreview panel :snapshot="draft.graph" preview-design/></section>
 <section v-if="tab==='history'||tab==='status'" :id="'workflow-panel-'+tab" class="wd-paper wd-empty" role="tabpanel" :aria-labelledby="'workflow-tab-'+tab"><Icon :name="tab==='history'?'clock':'flow'"/><h2>流程尚未发布</h2><p>当前为配置预览，尚未产生申请单据和审批记录。</p></section>
 </template>
</WorkflowDocument></template>
<style scoped>.preview-notice{padding:13px 17px;margin:0 0 18px;border:1px solid #eee0bf;background:#fffbf2;color:#917645;border-radius:8px;font-size:12px;line-height:1.8}.preview-notice.error{background:#fff0f1;border-color:#efd9dd;color:#ad5260}.wd-paper{padding-bottom:24px}.draft-route{padding-bottom:0}</style>
