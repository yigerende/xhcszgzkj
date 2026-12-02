<script setup lang="ts">
import {computed} from 'vue'
import {formatDate} from './api'
import {approvalText} from './flow-api'
import {displayValue,type BusinessRecord,type ModelField,type MobileListConfig,type WorkspaceAppearance} from './model-api'
import WorkspaceCell from './WorkspaceCell.vue'
import Icon from './Icon.vue'
const props=defineProps<{record:BusinessRecord;fields:ModelField[];columns:ModelField[];config?:MobileListConfig;titleField?:string;detailLinks?:string[];statusField?:string;appearance?:WorkspaceAppearance}>()
defineEmits<{open:[]}>()
const fields=computed(()=>new Map(props.fields.map(f=>[f.key,f])))
const status=computed(()=>fields.value.get(props.config?.statusField??props.statusField??''))
const summary=computed(()=>(props.config?.fields??props.columns.map(f=>f.key).filter(k=>k!==props.titleField&&k!==status.value?.key).slice(0,4)).flatMap(k=>{const f=fields.value.get(k);return f&&k!==props.titleField&&k!==status.value?.key?[f]:[]}))
const link=(key:string)=>(props.detailLinks??[props.titleField||'']).includes(key)
</script>
<template><article class="mobile-record-card" :data-record-id="record.id">
 <div class="mrc-meta"><span v-if="config?.showNumber!==false">NO. {{record.number}}</span><span v-else>业务记录</span><span v-if="status" class="mrc-status"><WorkspaceCell :field="status" :value="record.data[status.key]" :appearance="appearance"/></span><span v-else-if="config?.showApproval!==false" class="mrc-approval" :data-status="record.approval_status">{{record.archived?'已归档':approvalText(record.approval_status)}}</span></div>
 <h3><button v-if="titleField&&fields.has(titleField)&&link(titleField)" :data-detail-field="titleField" @click="$emit('open')">{{record.title}}<Icon name="chevronRight"/></button><span v-else>{{record.title}}</span></h3>
 <dl v-if="summary.length"><div v-for="f in summary" :key="f.key"><dt>{{f.label}}</dt><dd><button v-if="link(f.key)" :data-detail-field="f.key" @click="$emit('open')"><WorkspaceCell :field="f" :value="record.data[f.key]" :appearance="appearance"/></button><WorkspaceCell v-else :field="f" :value="record.data[f.key]" :appearance="appearance"/></dd></div></dl>
 <footer><span v-if="config?.showUpdatedAt!==false">{{formatDate(record.updated_at)}}</span><span v-if="status&&config?.showApproval!==false">{{approvalText(record.approval_status)}}</span><button @click="$emit('open')">查看详情 <span aria-hidden="true">→</span></button></footer>
 <div v-if="config?.showActions!==false&&$slots.actions" class="mrc-actions"><slot name="actions"/></div>
</article></template>
<style scoped>
.mobile-record-card{background:#fff;border:1px solid #e2e8f1;border-radius:14px;padding:16px;margin:12px 0;box-shadow:0 3px 12px #253f6710;color:#243956;min-width:0}.mrc-meta{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:11px;color:#718299;min-height:24px}.mrc-status,.mrc-approval{border-radius:5px;padding:4px 7px;background:#edf3ff;color:#3466c5;font-size:11px}.mrc-approval[data-status=APPROVED]{background:#edf7f1;color:#23774e}.mrc-approval[data-status=RETURNED]{background:#fff5e6;color:#a06c22}.mobile-record-card h3{font-size:16px;line-height:1.5;margin:11px 0 14px;overflow-wrap:anywhere}.mobile-record-card button{border:0;background:none;font:inherit;text-align:left;color:inherit;padding:0;cursor:pointer}.mobile-record-card h3 button{width:100%;display:flex;align-items:center;justify-content:space-between;gap:12px;font-weight:650;min-height:36px}.mobile-record-card h3 .icon{width:17px;height:17px;flex-shrink:0;color:#9aabc1}.mobile-record-card dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px 18px;margin:0 0 15px}.mobile-record-card dl>div{min-width:0;display:block}.mobile-record-card dt{font-size:11px;color:#78889f;margin-bottom:5px}.mobile-record-card dd{margin:0;text-align:left;font-size:13px;line-height:1.5;overflow-wrap:anywhere;color:#354c68}.mobile-record-card dd button{color:#3267bd;min-height:30px}.mobile-record-card footer{display:flex;justify-content:space-between;align-items:center;gap:8px;border-top:1px solid #eef1f6;padding-top:10px;font-size:11px;color:#7a8b9f}.mobile-record-card footer button{color:#3568c5;font-size:12px;min-height:36px;white-space:nowrap;margin-left:auto}.mrc-actions{border-top:1px solid #eef1f6;padding-top:8px;margin-top:5px}.mobile-record-card:focus-within{border-color:#8aace7}.mrc-status :deep(.wc-tag){padding:0;background:none}
</style>
