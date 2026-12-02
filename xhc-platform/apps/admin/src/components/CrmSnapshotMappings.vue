<script setup lang="ts">
import {ref,watch} from 'vue'
import {api} from '../../../../packages/shared/api'
const props=defineProps<{config:any;kinds:string[];names:Record<string,string>}>()
const kind=ref('quotes'),options=ref<any>(null),error=ref('')
async function load(){error.value='';try{options.value=await api('/admin/crm/snapshot-options/'+kind.value)}catch(e){error.value=(e as Error).message;options.value=null}}
watch(kind,load,{immediate:true})
function change(target:string,source:string){props.config.snapshotMappings||={};props.config.snapshotMappings[kind.value]||={};props.config.snapshotMappings[kind.value][target]=source}
</script>
<template><section class="snapshot-mappings"><header><div><h3>完整审批快照字段映射</h3><p>全部来源字段都必须映射；产品明细、税折扣和附件固定在提交版本。扩展字段先在建模中添加，再绑定到此处。</p></div><el-button @click="load">刷新模型字段</el-button></header><el-select v-model="kind"><el-option v-for="k in kinds" :key="k" :value="k" :label="names[k]||k"/></el-select><el-alert v-if="error" :title="error" type="info" :closable="false"/><div class="mapping-grid" v-if="options"><label v-for="f in options.sources" :key="f.key"><span>{{f.label}}</span><el-select :model-value="Object.keys({...options.mappings,...config.snapshotMappings?.[kind]}).find(k=>({...options.mappings,...config.snapshotMappings?.[kind]})[k]===f.key)" placeholder="选择审批模型字段" @change="change($event,f.key)"><el-option v-for="t in options.targets.filter((x:any)=>!['title','kind','customer','summary','source_number','source_version','source_owner','source_status'].includes(x.key))" :key="t.key" :value="t.key" :label="t.label"/></el-select></label></div></section></template>
<style scoped>.snapshot-mappings{margin-top:22px;padding:22px;background:#f7f9fd;border:1px solid #e3eaf4;border-radius:10px}header{display:flex;align-items:center;justify-content:space-between;gap:20px}h3{margin:0;color:#284368;font-size:15px}p{font-size:12px;color:#77869b;line-height:1.8}.mapping-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:15px;margin-top:20px}label{display:flex;align-items:center;gap:12px;font-size:13px}label>span{width:110px;flex-shrink:0}.el-alert{margin-top:15px}</style>
