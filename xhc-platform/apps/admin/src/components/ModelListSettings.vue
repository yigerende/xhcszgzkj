<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import PageBar from '../../../../packages/shared/PageBar.vue'
import ModelMobileListSettings from './ModelMobileListSettings.vue'
import type {ModelSchema} from '../../../../packages/shared/model-api'
const props=defineProps<{schema:ModelSchema}>()
defineEmits<{permissions:[]}>()
const keyword=ref(''),tab=ref('fields'),page=ref(1),pageSize=ref(10)
watch(keyword,()=>page.value=1)
const fields=computed(()=>props.schema.fields.filter(f=>!['section','subtable','attachment','location'].includes(f.type)))
const filtered=computed(()=>fields.value.filter(f=>(f.label+' '+f.key).toLowerCase().includes(keyword.value.toLowerCase())))
function view(){return props.schema.view??={columns:[],filters:[],sort:'number',direction:'DESC'}}
function column(key:string){return props.schema.view?.columns.find(c=>c.field===key)}
function filterable(type:string){return !['person','department','browser','reference','textarea'].includes(type)}
function toggle(key:string,on:boolean){const v=view();if(on&&!column(key)&&v.columns.length<15)v.columns.push({field:key,width:160});else if(!on)v.columns=v.columns.filter(c=>c.field!==key)}
function set(key:string,property:string,value:any){const c=column(key);if(!c)return;if(property==='label'){const label=String(value);if(label)c.label=label;else delete c.label}else if(property==='width')c.width=Number(value)||160;else c.align=value}
function order(key:string,index:number,filter=false){const v=view();if(filter){const from=v.filters.indexOf(key);if(from>=0)v.filters.splice(Math.max(0,Math.min(v.filters.length-1,index-1)),0,v.filters.splice(from,1)[0]!)}else{const from=v.columns.findIndex(c=>c.field===key);if(from>=0)v.columns.splice(Math.max(0,Math.min(v.columns.length-1,index-1)),0,v.columns.splice(from,1)[0]!)}}
function filter(key:string,on:boolean){const v=view();if(on&&!v.filters.includes(key)&&v.filters.length<8)v.filters.push(key);else if(!on)v.filters=v.filters.filter(k=>k!==key)}
function linked(key:string){return (props.schema.view?.detailLinks??[props.schema.titleField]).includes(key)}
function link(key:string,on:boolean){const v=view(),a=v.detailLinks??[props.schema.titleField];v.detailLinks=on?[...new Set([...a,key])]:a.filter(k=>k!==key)}
</script>
<template>
 <div class="list-config-head"><div><h2>台账列表配置</h2><p>每个字段一行，集中配置显示、查询和详情入口。保存并发布后生效。</p></div><el-button @click="$emit('permissions')">数据与字段权限 ↗</el-button></div>
 <el-tabs v-model="tab"><el-tab-pane label="列表字段" name="fields"/><el-tab-pane label="手机展示" name="mobile"/></el-tabs>
 <ModelMobileListSettings v-if="tab==='mobile'" :schema="schema"/>
 <template v-else>
  <div class="grid-tools"><el-input v-model="keyword" clearable placeholder="搜索字段名称或标识" aria-label="搜索列表配置字段"/><span>已显示 <b>{{schema.view?.columns.length||0}}</b> / 15 列</span><span>查询条件 <b>{{schema.view?.filters.length||0}}</b> / 8 项</span><el-button v-if="!schema.view" @click="view">启用自定义列表</el-button></div>
  <el-table :data="filtered.slice((page-1)*pageSize,page*pageSize)" border max-height="560" class="field-config-grid" row-key="key" empty-text="没有匹配的字段">
   <el-table-column label="显示" width="66" fixed="left" align="center"><template #default="{row}"><el-checkbox :aria-label="'显示 '+row.label" :model-value="!!column(row.key)" :disabled="!column(row.key)&&(schema.view?.columns.length||0)>=15" @change="toggle(row.key,!!$event)"/></template></el-table-column>
   <el-table-column label="字段" width="190" fixed="left"><template #default="{row}"><b>{{row.label}}</b><small>{{row.key}}</small></template></el-table-column>
   <el-table-column label="列表显示名称" min-width="165"><template #default="{row}"><el-input :aria-label="row.label+' 显示名称'" :disabled="!column(row.key)" :model-value="column(row.key)?.label||''" :placeholder="row.label" maxlength="50" @update:model-value="set(row.key,'label',$event)" @change="set(row.key,'label',String($event).trim())"/></template></el-table-column>
   <el-table-column label="显示顺序" width="115"><template #default="{row}"><el-input-number v-if="column(row.key)" :aria-label="row.label+' 显示顺序'" :model-value="schema.view!.columns.findIndex(c=>c.field===row.key)+1" :min="1" :max="schema.view!.columns.length" :precision="0" controls-position="right" @change="order(row.key,Number($event)||1)"/><span v-else>—</span></template></el-table-column>
   <el-table-column label="链接详情" width="88" align="center"><template #default="{row}"><el-checkbox :aria-label="row.label+' 链接详情'" :model-value="linked(row.key)" @change="link(row.key,!!$event)"/></template></el-table-column>
   <el-table-column label="查询条件" width="88" align="center"><template #default="{row}"><el-checkbox :aria-label="row.label+' 查询条件'" :model-value="schema.view?.filters.includes(row.key)||false" :disabled="!filterable(row.type)||(!schema.view?.filters.includes(row.key)&&(schema.view?.filters.length||0)>=8)" @change="filter(row.key,!!$event)"/></template></el-table-column>
   <el-table-column label="查询顺序" width="115"><template #default="{row}"><el-input-number v-if="schema.view?.filters.includes(row.key)" :aria-label="row.label+' 查询顺序'" :model-value="schema.view.filters.indexOf(row.key)+1" :min="1" :max="schema.view.filters.length" :precision="0" controls-position="right" @change="order(row.key,Number($event)||1,true)"/><span v-else>—</span></template></el-table-column>
   <el-table-column label="默认排序" width="88" align="center"><template #default="{row}"><el-checkbox :aria-label="row.label+' 默认排序'" :disabled="!filterable(row.type)" :model-value="schema.view?.sort===row.key" @change="view().sort=$event?row.key:'number'"/></template></el-table-column>
   <el-table-column label="列宽（px）" width="125"><template #default="{row}"><el-input-number v-if="column(row.key)" :aria-label="row.label+' 列宽'" :model-value="column(row.key)!.width" :min="80" :max="600" :precision="0" controls-position="right" @change="set(row.key,'width',$event)"/><span v-else>—</span></template></el-table-column>
   <el-table-column label="对齐方式" width="115"><template #default="{row}"><el-select :aria-label="row.label+' 对齐方式'" :disabled="!column(row.key)" :model-value="column(row.key)?.align||'left'" @change="set(row.key,'align',$event)"><el-option label="居左" value="left"/><el-option label="居中" value="center"/><el-option label="居右" value="right"/></el-select></template></el-table-column>
  </el-table><PageBar v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" unit="字段"/>
  <div class="sort-settings"><b>列表默认排序</b><el-select :model-value="schema.view?.sort||'number'" aria-label="列表默认排序" @change="view().sort=$event"><el-option value="number" label="单据编号"/><el-option value="updated_at" label="更新时间"/><el-option v-for="f in fields.filter(f=>filterable(f.type))" :key="f.key" :value="f.key" :label="f.label"/></el-select><el-radio-group :model-value="schema.view?.direction||'DESC'" @change="view().direction=$event as 'ASC'|'DESC'"><el-radio-button value="DESC">降序</el-radio-button><el-radio-button value="ASC">升序</el-radio-button></el-radio-group></div>
  <p class="config-note">字段权限由建模统一控制，列表、详情和导出共用。独立工作视图的列范围在“视图与统计”维护；列表名称、列宽和对齐可复用。</p>
 </template>
</template>
<style scoped>
.list-config-head,.grid-tools,.sort-settings{display:flex;align-items:center;gap:18px;flex-wrap:wrap}.list-config-head{justify-content:space-between}.list-config-head h2{font-size:17px;margin:0 0 9px}.list-config-head p,.config-note{color:var(--el-text-color-secondary);font-size:12px;line-height:1.8}.grid-tools{padding:6px 0 18px;font-size:12px;color:var(--el-text-color-secondary)}.grid-tools>.el-input{width:280px}.grid-tools b{color:var(--el-color-primary)}.field-config-grid{font-size:12px}.field-config-grid small{display:block;margin-top:5px;font-size:10px;color:var(--el-text-color-secondary)}.field-config-grid :deep(.el-input-number){width:94px}.field-config-grid :deep(.el-table__header th){background:var(--el-fill-color-light);height:46px}.field-config-grid :deep(.el-table__cell){padding:11px 0}.sort-settings{padding:22px 0;border-bottom:1px solid var(--el-border-color-light);font-size:12px}.sort-settings>.el-select{width:200px}.config-note{margin-top:18px}
</style>

