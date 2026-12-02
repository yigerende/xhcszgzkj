<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,computed} from 'vue'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import {ElMessage,ElMessageBox} from 'element-plus'
import {useUnsavedChanges} from '../../../../packages/shared/useUnsavedChanges'
const props=defineProps<{modelId?:string}>(),auth=useAuth(),model=ref(props.modelId||''),models=ref<any[]>([]),flows=ref<any[]>([]),entry=ref<any>(),busy=ref(false),error=ref(''),saved=ref('')
const writable=computed(()=>['flows:write','flows:publish'].every(auth.can))
const saving=ref(false)
let loading:AbortController|undefined
async function load(){
 loading?.abort()
 if(!model.value){entry.value=undefined;busy.value=false;return}
 const request=new AbortController()
 loading=request
 entry.value=undefined;busy.value=true;error.value=''
 try{
  const result=await api('/admin/flow-entry-bindings/'+model.value,{signal:request.signal})
  if(request.signal.aborted)return
  entry.value=result;saved.value=JSON.stringify(result.configuration)
 }catch(e){if(!request.signal.aborted)error.value=(e as Error).message}
 finally{if(!request.signal.aborted)busy.value=false}
}
async function save(){if(!entry.value||saving.value)return;saving.value=true;error.value='';try{entry.value=await api('/admin/flow-entry-bindings/'+model.value,{method:'PUT',body:JSON.stringify(entry.value)});saved.value=JSON.stringify(entry.value.configuration);ElMessage.success('流程入口已保存，表单和台账数据保持不变')}catch(e){error.value=(e as Error).message}finally{saving.value=false}}
const dirty=computed(()=>!!entry.value&&JSON.stringify(entry.value.configuration)!==saved.value)
const {leave:allowLeave}=useUnsavedChanges(()=>dirty.value,async()=>{try{await ElMessageBox.confirm('流程入口有未保存的调整，确定放弃？','未保存的配置',{confirmButtonText:'放弃调整',cancelButtonText:'继续编辑'});return true}catch{return false}},undefined,()=>saving.value)
async function choose(value:string){if(await allowLeave()){model.value=value;await load()}}
onBeforeUnmount(()=>loading?.abort());defineExpose({allowLeave})
onMounted(async()=>{void load();try{const [m,f]=await Promise.all([api<any[]>('/admin/models'),api<any[]>('/admin/flow-designs')]);models.value=m.filter(x=>x.published_version>0);flows.value=f.filter(x=>x.published_version>0)}catch(e){error.value=(e as Error).message}})
</script>
<template><section v-loading="busy||saving"><p class="binding-note">在这里设置台账新建入口发起哪个流程，以及当前单据提交哪个审批。流程必须已发布，实际使用仍检查当前员工的发起、模型和数据权限。</p><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form label-position="top"><el-form-item label="选择来源模型"><el-select  :model-value="model" filterable placeholder="按名称搜索已发布模型" @change="choose"><el-option v-for="m in models" :key="m.id" :value="m.id" :label="m.name+' · '+m.id"/></el-select></el-form-item><template v-if="entry"><el-form-item label="台账新建时发起流程"><el-select v-model="entry.configuration.createWorkflow" filterable clearable :disabled="!writable"><el-option v-for="f in flows" :key="f.id" :value="f.id" :label="f.name+' · '+f.id"/></el-select><small>留空沿用直接新增；已有创建来源约束仍有效，不能绕过审批建账。</small></el-form-item><el-form-item label="单据默认审批流程"><el-select v-model="entry.configuration.workflowId" filterable clearable :disabled="!writable"><el-option v-for="f in flows" :key="f.id" :value="f.id" :label="f.name+' · '+f.id"/></el-select><small>所选流程必须引用当前模型；单据版本匹配且员工有权时优先选中，其他已授权流程仍可选择。</small></el-form-item><el-button type="primary" :disabled="!writable" :loading="saving" @click="save">保存流程入口</el-button></template></el-form></section></template>
<style scoped>.binding-note,small{font-size:12px;line-height:1.9;color:#7c8fa9}.el-select{width:100%}small{display:block;margin-top:7px}</style>
