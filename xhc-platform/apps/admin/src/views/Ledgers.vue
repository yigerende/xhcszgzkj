<script setup lang="ts">
import ConfigurationUsage from '../components/ConfigurationUsage.vue'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {useRoute} from 'vue-router'
import {useUnsavedChanges} from '../../../../packages/shared/useUnsavedChanges'
import {ElMessage,ElMessageBox} from 'element-plus'
import {api,formatDate} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import ManagementLink from '../../../../packages/shared/ManagementLink.vue'
import Icon from '../../../../packages/shared/Icon.vue'
import EngineCategories from '../components/EngineCategories.vue'
import ServerTable from '../components/ServerTable.vue'
import LedgerPreview from '../components/LedgerPreview.vue'
import ModelListSettings from '../components/ModelListSettings.vue'
import ModelWorkspaceSettings from '../components/ModelWorkspaceSettings.vue'
import ModelSecurity from '../components/ModelSecurity.vue'
import ActionStudio from '../components/ActionStudio.vue'

const auth=useAuth(),route=useRoute(),search=ref(''),category=ref(''),selected=ref(String(route.query.model||'')),tab=ref('list'),busy=ref(false),error=ref(''),revision=ref(0)
const preview=ref(false),previewEntry=ref<any>()
async function previewRow(id:string){try{const entry=await api('/admin/ledgers/'+id);const source={...entry.schema};delete source.view;delete source.workspace;previewEntry.value={...entry,id,schema:{...source,...entry.configuration}};preview.value=true}catch(e){error.value=(e as Error).message}}
function previewDraft(){previewEntry.value={...entry.value,schema:schema.value};preview.value=true}
const entry=ref<any>(),schema=ref<ModelSchema>(),saved=ref('')
const writable=computed(()=>['models:write','models:publish'].every(auth.can))
function configuration(){
 if(!schema.value)return {}
 const value:any={}
 if(schema.value.view)value.view=schema.value.view
 if(schema.value.workspace){value.workspace={...schema.value.workspace};for(const key of ['workflowId','createWorkflow','entryReference','entryMappings'])delete value.workspace[key]}
 return value
}
const dirty=computed(()=>!!schema.value&&JSON.stringify(configuration())!==saved.value)
let detailRequest:AbortController|undefined
async function load(){
 detailRequest?.abort()
 if(!selected.value)return
 const request=new AbortController()
 detailRequest=request
 busy.value=true;error.value='';schema.value=undefined;entry.value=undefined
 try{
  const detail=await api('/admin/ledgers/'+selected.value,{signal:request.signal})
  if(request.signal.aborted)return
  const base=structuredClone(detail.schema) as ModelSchema
  delete base.view;delete base.workspace
  const next:ModelSchema={...base,...structuredClone(detail.configuration)}
  // Published workspaces may omit empty collections. Initialize only the editable copy.
  if(next.workspace){
   next.workspace.views??=[]
   next.workspace.relations??=[]
   next.workspace.metrics??=[]
  }
  entry.value=detail;schema.value=next;saved.value=JSON.stringify(configuration())
 }catch(e){if(!request.signal.aborted)error.value=(e as Error).message}
 finally{if(!request.signal.aborted)busy.value=false}
}
const {leave}=useUnsavedChanges(()=>dirty.value,async()=>{try{await ElMessageBox.confirm('台账配置尚未保存，确定放弃调整？','未保存的配置',{confirmButtonText:'放弃调整',cancelButtonText:'继续编辑'});return true}catch{return false}})
async function back(){if(await leave()){selected.value='';entry.value=undefined;schema.value=undefined;revision.value++}}
async function save(){
 if(!entry.value||!schema.value||!writable.value)return
 busy.value=true;error.value=''
 try{
  entry.value=await api('/admin/ledgers/'+selected.value,{method:'PUT',body:JSON.stringify({version:entry.value.version,modelVersion:entry.value.modelVersion,configuration:configuration()})})
  saved.value=JSON.stringify(configuration());revision.value++;ElMessage.success('台账配置已发布，基础表单和流程版本未改变')
 }catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
onBeforeUnmount(()=>detailRequest?.abort())
watch(selected,()=>{tab.value='list';void load()},{immediate:true})
</script>

<template>
 <el-alert v-if="error" :title="error" type="error" :closable="false"/>
 <template v-if="!selected">
  <div class="ep-page-head"><div><h1>台账管理</h1><p>引用已发布模型，配置查询列表、工作视图、统计和业务按钮。</p></div><ManagementLink class="btn" to="/models">管理基础模型 ↗</ManagementLink></div>
  <div class="ledger-workspace"><EngineCategories v-model="category" kind="models" item-label="台账"/><section class="panel">
   <header class="ep-card-head"><h2>业务台账</h2><el-input v-model="search" clearable maxlength="100" placeholder="搜索台账名称、模型标识或说明" aria-label="搜索台账" style="width:min(350px,60%)"/></header>
   <ServerTable endpoint="/admin/lists/ledgers" :params="{categoryId:category,descendants:'true',q:search}" :refresh="revision" empty-text="先发布基础模型，再为它配置台账">
    <el-table-column label="台账 / 来源模型" min-width="220"><template #default="{row}"><div class="ledger-name"><Icon name="table"/><div><b>{{row.name}}</b><small>{{row.id}}</small></div></div></template></el-table-column>
    <el-table-column prop="category_name" label="所属分类" min-width="110"/>
    <el-table-column prop="description" label="说明" min-width="170" show-overflow-tooltip/>
    <el-table-column label="引用模型" width="120"><template #default="{row}"><el-tag type="info">V{{row.published_version}}</el-tag></template></el-table-column>
    <el-table-column label="模型更新时间" min-width="155"><template #default="{row}">{{formatDate(row.updated_at)}}</template></el-table-column>
    <el-table-column label="操作" width="300" fixed="right"><template #default="{row}"><el-button link type="primary" @click="selected=row.id">配置台账 →</el-button><el-button link type="primary" @click="previewRow(row.id)">预览数据</el-button><ConfigurationUsage :model="row.id"/></template></el-table-column>
   </ServerTable>
  </section></div>
 </template>
 <section v-else v-loading="busy" class="ledger-editor">
  <header class="ledger-head"><div class="ledger-heading"><el-button aria-label="返回台账列表" @click="back">‹</el-button><span class="ledger-mark"><Icon name="table"/></span><div><h1>{{entry?.name||'台账配置'}}</h1><p>引用模型 {{selected}} · V{{entry?.modelVersion}} · 台账配置 {{entry?.version?'V'+entry.version:'沿用原有配置'}}</p></div></div><div class="ledger-tools"><ManagementLink :to="{path:'/models',query:{model:selected}}">查看基础模型 ↗</ManagementLink><ManagementLink v-if="auth.can('permissions:write')" :to="{path:'/navigation',query:{model:selected}}">挂到菜单 ↗</ManagementLink><el-button :disabled="busy||!schema" @click="previewDraft">预览列表数据</el-button><el-button :disabled="busy" @click="async()=>{if(await leave())await load()}">重新加载</el-button><el-button v-if="writable" type="primary" :loading="busy" @click="save">保存并发布台账</el-button></div></header>
  <el-alert v-if="entry&&entry.savedModelVersion!==entry.modelVersion" title="基础模型已有兼容的新版本，台账配置继续生效。可核对后保存到当前版本；历史表单及审批保持原版本。" type="warning" :closable="false"/>
  <nav class="ledger-tabs" aria-label="台账配置栏目"><button v-for="item in [{id:'list',name:'查询列表'},{id:'workspace',name:'视图与统计'},{id:'actions',name:'台账按钮'},{id:'security',name:'数据与字段权限'}]" :key="item.id" :class="{active:tab===item.id}" @click="tab=item.id">{{item.name}}</button><span>{{dirty?'有未保存调整':'基础表单由建模管理维护，审批由流程管理维护'}}</span></nav>
  <div v-if="schema" class="ledger-body">
   <el-form v-show="tab==='list'" :disabled="!writable||busy"><ModelListSettings :schema="schema" @permissions="tab='security'"/></el-form>
   <ModelWorkspaceSettings v-if="tab==='workspace'" :model-id="selected" :schema="schema" :disabled="!writable||busy" @list-settings="tab='list'" @permissions="tab='security'"/>
   <ActionStudio v-else-if="tab==='actions'&&auth.can('actions:read')" :model-id="selected" :model-version="entry.modelVersion" placement="BUTTON"/>
   <ModelSecurity v-else-if="tab==='security'&&auth.can('permissions:read')" :id="selected" :schema="schema"/>
   <el-empty v-else-if="tab!=='list'" description="当前账号没有此配置权限"/>
  </div>
 </section>
 <el-dialog v-model="preview" title="台账列表数据预览" width="min(1440px,96vw)" destroy-on-close><LedgerPreview v-if="preview&&previewEntry" :model="previewEntry.id||selected" :model-version="previewEntry.modelVersion" :schema="previewEntry.schema" :name="previewEntry.name"/></el-dialog>
</template>

<style scoped>
.ledger-workspace{display:flex;gap:18px;align-items:flex-start}.ledger-workspace>.panel{flex:1;min-width:0}.ledger-name{display:flex;align-items:center;gap:12px}.ledger-name>.icon{width:32px;height:32px;padding:7px;background:#edf3ff;color:#5578ca;border-radius:7px}.ledger-name small{display:block;font-size:10px;color:#8396b3;margin-top:7px}.ledger-head,.ledger-heading,.ledger-tools{display:flex;align-items:center;gap:14px}.ledger-head{justify-content:space-between;flex-wrap:wrap;padding:22px;background:var(--el-bg-color,#fff);border:1px solid var(--el-border-color,#e1e9f4);border-radius:10px 10px 0 0}.ledger-heading h1{font-size:21px;margin:0 0 7px}.ledger-heading p{font-size:12px;color:#8395ac;margin:0}.ledger-mark{width:42px;height:42px;background:#edf3ff;color:#5074cb;display:grid;place-items:center;border-radius:9px}.ledger-tools a{font-size:12px;color:#4269c6}.ledger-tabs{display:flex;gap:22px;align-items:center;padding:0 24px;border:1px solid var(--el-border-color,#e1e9f4);border-top:0;background:var(--el-bg-color,#fff)}.ledger-tabs button{padding:19px 0;background:none;border:0;border-bottom:2px solid transparent;color:#7b8da6;cursor:pointer}.ledger-tabs button.active{color:#416cd0;border-bottom-color:#416cd0}.ledger-tabs span{margin-left:auto;font-size:11px;color:#8e9cb0}.ledger-body{padding:26px;background:var(--el-bg-color,#fff);min-height:420px;border:1px solid var(--el-border-color,#e1e9f4);border-top:0;border-radius:0 0 10px 10px}.ledger-workspace :deep(.el-table){font-size:12px}@media(max-width:1000px){.ledger-tools{flex-wrap:wrap}.ledger-tabs{gap:14px}.ledger-tabs span{display:none}}
</style>
