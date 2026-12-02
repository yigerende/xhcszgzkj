<script setup lang="ts">
import {computed} from 'vue'
import MobileRecordCard from './MobileRecordCard.vue'
import {displayValue,type BusinessRecord,type ModelField,type WorkspaceAppearance,type MobileListConfig,type LedgerColumn} from './model-api'
import Icon from './Icon.vue'
import WorkspaceCell from './WorkspaceCell.vue'
const props=defineProps<{listColumns?:LedgerColumn[];mobileConfig?:MobileListConfig;statusField?:string;rows:BusinessRecord[];columns:ModelField[];mobile?:boolean;busy?:boolean;appearance?:WorkspaceAppearance;titleField?:string;detailLinks?:string[];fields?:ModelField[]}>()
defineEmits<{open:[row:BusinessRecord]}>()
const displayed=computed(()=>props.columns.filter(f=>f.key!==props.titleField))
const secondary=computed(()=>(props.appearance?.secondaryFields||[]).filter(k=>(props.fields||props.columns).some(f=>f.key===k)))
function link(key:string){return (props.fields||props.columns).some(f=>f.key===key)&&(props.detailLinks??(props.titleField?[props.titleField]:[])).includes(key)}
const titleLink=computed(()=>props.titleField?link(props.titleField):props.detailLinks===undefined)
function width(key:string){const c=props.listColumns?.find(c=>c.field===key),w=c?.width??props.appearance?.columnStyles?.find(c=>c.field===key)?.width;return {minWidth:w?w+'px':undefined,width:w?w+'px':undefined,textAlign:c?.align||'left'}}
function label(f:ModelField){return props.listColumns?.find(c=>c.field===f.key)?.label||f.label}
</script>
<template><div class="mw-rows" :class="{mobile,compact:appearance?.density==='compact'}" :aria-busy="busy">
 <p v-if="busy" class="mw-empty" role="status">正在读取授权记录…</p>
 <div v-else-if="!rows.length" class="mw-empty"><span class="mw-empty-icon"><Icon :name="appearance?.icon||'ledger'"/></span><b>暂无业务记录</b><p>新增记录或提交申请后，会按当前权限显示在这里。</p></div>
 <div v-else-if="mobile" class="mw-record-cards"><MobileRecordCard v-for="r in rows" :key="r.id" :record="r" :fields="fields||columns" :columns="columns" :config="mobileConfig" :status-field="statusField" :appearance="appearance" :title-field="titleField" :detail-links="detailLinks" @open="$emit('open',r)"><template v-if="$slots.actions&&!r.archived" #actions><slot name="actions" :row="r"/></template></MobileRecordCard></div><div v-else class="mw-table-scroll"><table><thead><tr><th :style="width(titleField||'')">{{listColumns?.find(c=>c.field===titleField)?.label||fields?.find(f=>f.key===titleField)?.label||'名称 / 编号'}}</th><th v-for="f in displayed" :key="f.key" :style="width(f.key)">{{label(f)}}</th><th class="mw-operation">操作</th></tr></thead><tbody><tr v-for="r in rows" :key="r.id"><td :style="width(titleField||'')"><div class="mw-entity" :title="r.title"><span class="mw-entity-icon" aria-hidden="true"><Icon :name="appearance?.icon||'ledger'"/></span><div><button v-if="titleLink" class="mw-record-title mw-field-link" :data-detail-field="titleField" @click="$emit('open',r)">{{r.title}}</button><span v-else class="mw-record-title">{{r.title}}</span><small>NO. {{r.number}}<template v-for="key in secondary" :key="key"> · {{displayValue(r.data[key])}}</template></small></div></div></td><td v-for="f in displayed" :key="f.key" :style="width(f.key)"><button v-if="link(f.key)" class="mw-field-link" :data-detail-field="f.key" @click="$emit('open',r)"><WorkspaceCell :field="f" :value="r.data[f.key]" :appearance="appearance"/></button><WorkspaceCell v-else :field="f" :value="r.data[f.key]" :appearance="appearance"/></td><td class="mw-operation"><button class="mw-text" @click="$emit('open',r)">查看</button><slot v-if="$slots.actions&&!r.archived" name="actions" :row="r"/></td></tr></tbody></table></div>
</div></template>
