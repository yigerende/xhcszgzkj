<script setup lang="ts">
import {computed} from 'vue'
import type {ModelSchema} from '../../../../packages/shared/model-api'
const props=defineProps<{schema:ModelSchema;rule:any}>()
const tables=computed(()=>props.schema.fields.filter(f=>f.type==='subtable'))
const columns=(key:string)=>tables.value.find(f=>f.key===key)?.config?.fields||[]
function reset(){props.rule.field='';props.rule.mappings={}}
</script>
<template><div class="table-match-editor">
<p>按唯一行标识核对目标明细。正式提交必须完整覆盖，不能漏行、加行、重复或修改受保护列；草稿允许暂未填完。</p>
<div class="pair"><el-form-item label="填写明细"><el-select v-model="rule.rows" @change="reset"><el-option v-for="f in tables" :key="f.key" :label="f.label" :value="f.key"/></el-select></el-form-item><el-form-item label="依据明细（建议绑定只读取数）"><el-select v-model="rule.targetRows" @change="reset"><el-option v-for="f in tables" :key="f.key" :label="f.label" :value="f.key"/></el-select></el-form-item></div>
<el-form-item label="两表同名的唯一行标识"><el-select v-model="rule.field"><el-option v-for="f in columns(rule.rows).filter(f=>f.type==='text'&&columns(rule.targetRows).some(t=>t.key===f.key&&t.type==='text'))" :key="f.key" :label="f.label" :value="f.key"/></el-select></el-form-item>
<div class="pair" v-for="f in columns(rule.rows)" :key="f.key"><span>{{f.label}}</span><el-select :model-value="rule.mappings[f.key]||''" clearable placeholder="选择依据列以保护内容" @change="(v:any)=>v?rule.mappings[f.key]=v:delete rule.mappings[f.key]"><el-option v-for="t in columns(rule.targetRows).filter(t=>t.type===f.type)" :key="t.key" :label="t.label" :value="t.key"/></el-select></div>
</div></template>
<style scoped>.table-match-editor p{color:var(--el-text-color-secondary);line-height:1.7}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:center;margin:10px 0}.el-select{width:100%}</style>
