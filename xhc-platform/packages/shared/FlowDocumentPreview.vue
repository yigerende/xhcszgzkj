<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
import {api} from './api'
import type {ModelSchema,RecordData} from './model-api'
import WorkflowDocument,{type DocumentTab} from './WorkflowDocument.vue'
import ModelFields from './ModelFields.vue'
import FlowRoutePreview from './FlowRoutePreview.vue'
import FlowOpinionInput from './FlowOpinionInput.vue'
import Icon from './Icon.vue'
const props=defineProps<{workflowId:string;source:string}>()
const preview=ref<{name:string;modelName:string;modelVersion:number;version:number;schema:ModelSchema;graph:unknown}>(),data=ref<RecordData>({}),comment=ref(''),tab=ref<DocumentTab>('form'),error=ref(''),mobile=ref(false),controller=new AbortController()
onMounted(async()=>{try{preview.value=await api('/admin/flow-designs/'+encodeURIComponent(props.workflowId)+'/document-preview?source='+props.source,{signal:controller.signal})}catch(e){if(!controller.signal.aborted)error.value=(e as Error).message}})
onBeforeUnmount(()=>controller.abort())
</script>
<template><div class="flow-document-preview" :class="{phone:mobile}"><WorkflowDocument :title="preview?.name||'流程预览'" :subtitle="preview?`${source==='draft'?'未启用配置':'流程版本 V'+preview.version} · ${preview.modelName} V${preview.modelVersion}`:''" status="仅预览" :mobile="mobile" v-model="tab">
 <template #actions><button @click="mobile=!mobile">{{mobile?'电脑预览':'手机预览'}}</button></template>
 <p v-if="error" role="alert" class="preview-error">{{error}}</p><p v-else-if="!preview" role="status">正在加载流程页面…</p>
 <template v-else><section v-show="tab==='form'" id="workflow-panel-form" class="wd-paper" role="tabpanel" aria-labelledby="workflow-tab-form"><header class="wd-paper-heading"><h2>{{preview.name}}</h2><p>申请节点表单预览</p></header><ModelFields continuous v-model="data" :schema="preview.schema" :mobile="mobile" disabled read-only/><div class="preview-opinion"><FlowOpinionInput v-model="comment" :settings="preview.schema.workflowOpinion" disabled/></div></section>
 <section v-if="tab==='route'" id="workflow-panel-route" class="wd-paper" role="tabpanel" aria-labelledby="workflow-tab-route"><FlowRoutePreview panel :snapshot="preview.graph" preview-design/></section>
 <section v-if="tab==='history'||tab==='status'" :id="'workflow-panel-'+tab" class="wd-paper wd-empty" role="tabpanel"><Icon :name="tab==='history'?'clock':'flow'"/><h2>{{tab==='history'?'尚无审批记录':'流程尚未发起'}}</h2><p>当前仅预览，不生成单据、待办或消息。需要模拟办理时，请使用“流程测试”。</p></section></template>
 <template v-if="preview" #footer><span>流程页面预览 · 不保存数据</span><button disabled>暂存草稿</button><button class="primary" disabled>提交审批</button></template>
 </WorkflowDocument></div></template>
<style scoped>.flow-document-preview{min-height:100dvh}.flow-document-preview.phone{max-width:390px;margin:0 auto;border-inline:1px solid var(--el-border-color,#e0e7f0)}.preview-opinion{padding:0 32px 28px}.phone .preview-opinion{padding:0 16px 20px}.preview-error{color:#ad5260;background:#fff0f1;padding:16px}.flow-document-preview :deep(.wd-footer)>span{margin-right:auto;font-size:12px;color:#8290a6}.phone :deep(.wd-footer)>span{width:100%;margin:0}</style>
