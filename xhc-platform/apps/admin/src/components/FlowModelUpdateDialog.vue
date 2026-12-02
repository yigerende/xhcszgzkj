<script setup lang="ts">
import {ref,computed,watch} from 'vue'
import {ElMessage} from 'element-plus'
import type {ModelSchema} from '../../../../packages/shared/model-api'
import {flowAdmin,type FlowDesign,type FlowModelUpdatePreview} from '../../../../packages/shared/flow-api'
const open=defineModel<boolean>({required:true}),props=defineProps<{flow:FlowDesign;workflowVersion:number}>(),emit=defineEmits<{updated:[value:FlowDesign,model:{name:string;schema:ModelSchema}];busy:[value:boolean]}>()
const versions=ref<{version:number;name:string}[]>([]),target=ref<number>(),plan=ref<FlowModelUpdatePreview>(),loading=ref(false),applying=ref(false),error=ref('')
const kinds:Record<string,string>={ADD:'新增',REMOVE:'移除',CHANGE:'字段调整',LAYOUT:'布局样式',SCHEMA:'模型设置'}
const hasNewFields=computed(()=>plan.value?.changes.some(c=>c.kind==='ADD'))
let generation=0
async function compare(){
 const request=++generation;plan.value=undefined;error.value='';if(!target.value){loading.value=false;return}
 loading.value=true
 try{const result=await flowAdmin.modelUpdatePreview(props.flow,target.value,props.workflowVersion);if(open.value&&request===generation)plan.value=result}catch(e){if(request===generation)error.value=(e as Error).message}finally{if(request===generation)loading.value=false}
}
async function load(){
 const request=++generation;target.value=undefined;plan.value=undefined;versions.value=[];error.value='';loading.value=true
 try{const result=await flowAdmin.modelUpdates(props.flow.id);if(!open.value||request!==generation)return;versions.value=result.versions.filter(v=>v.version>props.flow.definition.modelVersion);target.value=versions.value[0]?.version;await compare()}catch(e){if(request===generation)error.value=(e as Error).message}finally{if(request===generation)loading.value=false}
}
async function apply(){
 if(applying.value||!plan.value?.compatible||loading.value)return
 applying.value=true;emit('busy',true);error.value=''
 try{const model=await flowAdmin.schema(props.flow.definition.modelId,plan.value.targetVersion);const updated=await flowAdmin.updateModel(props.flow,plan.value.targetVersion,props.workflowVersion);emit('updated',updated,model);open.value=false;ElMessage.success(props.workflowVersion?'建模已同步，流程 V'+props.workflowVersion+' 已生效':'建模已同步，请启用流程')}catch(e){error.value=(e as Error).message;plan.value=undefined}finally{applying.value=false;emit('busy',false)}
}
watch(open,value=>{if(value)void load();else{generation++;loading.value=false}})
</script>
<template>
 <el-dialog v-model="open" title="更新流程绑定的建模" top="6vh" width="min(820px,94vw)" append-to-body :close-on-click-modal="false" :close-on-press-escape="!applying" :show-close="!applying">
  <div class="model-update">
   <div class="update-version"><div><span>当前绑定</span><b>{{flow.definition.modelId}} · V{{flow.definition.modelVersion}}</b></div><span class="version-arrow">→</span><label><span>同步到已发布版本</span><el-select v-model="target" aria-label="目标建模版本" :disabled="loading||applying||!versions.length" placeholder="暂无更高版本" @change="compare"><el-option v-for="v in versions" :key="v.version" :value="v.version" :label="v.name+' · V'+v.version+(v.version===versions[0]?.version?'（最新）':'')"/></el-select></label></div>
   <p class="update-scope">{{workflowVersion?'同步后直接应用到流程 V'+workflowVersion+'，该版本的在途流程同步更新。其他流程版本和已完成历史保持原样。':'同步后保存配置，启用流程后即可使用。'}}</p>
   <el-alert v-if="error" :title="error" type="error" :closable="false"/>
   <div v-if="loading" class="update-empty" role="status">正在对比表单与节点配置…</div>
   <div v-else-if="!versions.length&&!error" class="update-empty">已是最新发布版本。建模中的草稿修改需先发布，才会出现在这里。</div>
   <template v-if="plan">
    <h3>版本差异 <span>{{plan.changes.length}} 项</span></h3>
    <el-table :data="plan.changes" max-height="260" empty-text="表单定义相同，仅更新版本绑定" class="model-diff-table"><el-table-column label="变化" width="96"><template #default="{row}"><span :class="['diff-kind',row.kind.toLowerCase()]">{{kinds[row.kind]}}</span></template></el-table-column><el-table-column label="内容" min-width="180"><template #default="{row}"><b>{{row.label}}</b><small>{{row.key}}</small></template></el-table-column><el-table-column prop="summary" label="调整说明" min-width="210"/></el-table>
    <h3>节点表单影响</h3>
    <div class="update-nodes"><div v-for="(n,i) in plan.nodes" :key="i"><b>{{n.name}}</b><span>{{n.effect}}</span></div></div>
    <p class="update-note">操作人、出口条件、节点字段权限、独立表单和流程级联动保留。建模的布局变化会应用到继承节点。</p>
    <p v-if="hasNewFields" class="update-note">新增主表字段：已配置的申请节点可编辑，其他已配置节点默认隐藏。未配置的申请/归档沿用原默认行为；新增明细字段沿用所属明细表权限。同步后可调整。</p>
    <p v-if="plan.changes.some(c=>c.kind==='REMOVE'||c.kind==='CHANGE')" class="update-note">字段调整后，请复核节点脚本及依赖业务动作；在途单据仅支持兼容的表单版本调整，结构不兼容时请先创建新流程版本。</p>
    <div v-if="plan.blockers.length" class="update-blockers" role="alert"><b>以下配置需先处理</b><p v-for="item in plan.blockers" :key="item">{{item}}</p></div>
   </template>
  </div>
  <template #footer><el-button :disabled="applying" @click="open=false">关闭</el-button><el-button v-if="error" :disabled="applying" @click="load">重新检查</el-button><el-button type="primary" :loading="applying" :disabled="loading||!plan?.compatible" @click="apply">{{workflowVersion?'同步并应用当前版本':'同步建模'}}</el-button></template>
 </el-dialog>
</template>
<style scoped>
.model-update{max-height:calc(85vh - 125px);overflow-y:auto;padding-right:6px;color:var(--el-text-color-primary)}.update-version{display:flex;align-items:center;gap:22px;padding:20px;background:var(--el-fill-color-light);border-radius:12px}.update-version>div,.update-version>label{flex:1;min-width:0}.update-version span{display:block;color:var(--el-text-color-secondary);font-size:12px;margin-bottom:8px}.update-version b{font-size:14px;overflow-wrap:anywhere}.update-version .version-arrow{font-size:22px;margin:0}.update-version .el-select{width:100%}.update-scope,.update-note{font-size:12px;line-height:1.9;color:var(--el-text-color-secondary);margin:16px 0}.model-update h3{font-size:14px;margin:22px 0 12px}.model-update h3 span{font-size:12px;font-weight:400;color:var(--el-text-color-secondary);margin-left:8px}.model-diff-table b{font-size:12px;font-weight:500}.model-diff-table small{display:block;font-size:10px;color:var(--el-text-color-secondary);overflow-wrap:anywhere}.diff-kind{font-size:11px;color:var(--el-color-primary)}.diff-kind.remove{color:var(--el-color-danger)}.diff-kind.add{color:var(--el-color-success)}.update-nodes{max-height:180px;overflow:auto;border:1px solid var(--el-border-color-lighter);border-radius:8px}.update-nodes>div{display:flex;gap:20px;padding:12px 14px;border-bottom:1px solid var(--el-border-color-lighter);font-size:12px}.update-nodes>div:last-child{border:0}.update-nodes b{min-width:100px;font-weight:500}.update-nodes span{color:var(--el-text-color-secondary)}.update-empty{padding:36px 10px;text-align:center;color:var(--el-text-color-secondary)}.update-blockers{background:var(--el-color-warning-light-9);padding:15px;border-radius:8px;color:var(--el-color-warning-dark-2);font-size:12px;line-height:1.8}.update-blockers p{margin:8px 0 0}@media(max-width:600px){.update-version{gap:12px;padding:14px;flex-wrap:wrap}.update-version>div,.update-version>label{flex-basis:100%}.update-version .version-arrow{display:none}.update-nodes>div{display:block}.update-nodes span{display:block;margin-top:5px}}
</style>
