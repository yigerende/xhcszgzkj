<script setup lang="ts">
import {ref,onMounted,computed} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {useUnsavedChanges} from '../../../../packages/shared/useUnsavedChanges'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
const props=defineProps<{resourceId:string;options:any}>(),emit=defineEmits<{saved:[]}>(),auth=useAuth()
const draft=ref<any>(null),rules=ref<any[]>([]),busy=ref(false),loading=ref(false),error=ref('')
const baseline=ref(''),snapshot=()=>JSON.stringify({draft:draft.value,rules:rules.value})
const {leave}=useUnsavedChanges(()=>!!draft.value&&snapshot()!==baseline.value,async message=>{try{await ElMessageBox.confirm(message,'未保存的授权',{confirmButtonText:'放弃修改',cancelButtonText:'继续编辑',type:'warning'});return true}catch{return false}})
async function canLeave(){return !busy.value&&await leave()}
defineExpose({canLeave})
const types=[{id:'DEPARTMENT',name:'部门'},{id:'BRANCH',name:'分部'},{id:'ALL',name:'所有人'},{id:'USER',name:'人力资源'},{id:'ROLE',name:'角色'},{id:'POSITION',name:'岗位'}]
const kindName=computed(()=>draft.value?.kind==='TOP_MENU'?'前台顶部菜单':draft.value?.kind==='SIDE_MENU'?'模块左侧菜单':'功能操作权限')
function choices(type:string){
  if(type==='ALL')return [{id:'*',name:'所有有效员工'}]
  if(type==='USER')return (props.options.users||[]).map((u:any)=>({id:u.username,name:`${u.displayName}（${u.username}）${u.enabled?'':' · 已停用'}`}))
  if(type==='ROLE')return (props.options.roles||[]).map((r:any)=>({...r,name:r.name+(r.enabled?'':' · 已停用')}))
  if(type==='POSITION')return (props.options.positions||[]).map((p:any)=>({...p,name:`${p.name} · ${p.department}${p.enabled?'':' · 已停用'}`}))
  const units=props.options.units||[]
  return units.filter((u:any)=>type==='DEPARTMENT'?u.kind==='DEPARTMENT':['BRANCH','COMPANY'].includes(u.kind)).map((u:any)=>({...u,name:u.name+(u.parentId?' · '+(units.find((p:any)=>p.id===u.parentId)?.name||''):'' )}))
}
function changeType(rule:any){rule.subjectId=rule.subjectType==='ALL'?'*':'';rule.includeDescendants=false}
async function load(){loading.value=true;error.value='';try{const value=await api('/admin/access/resources/'+encodeURIComponent(props.resourceId));draft.value=value.resource;rules.value=value.rules;baseline.value=snapshot()}catch(e){error.value=(e as Error).message}finally{loading.value=false}}
async function save(){
  if(!draft.value.name.trim()||rules.value.some(r=>!r.subjectId||r.minLevel==null||r.maxLevel==null||r.minLevel>r.maxLevel)){ElMessage.warning('请完整选择授权对象，并检查安全等级区间');return}
  if(!rules.value.length||!draft.value.enabled){try{await ElMessageBox.confirm('保存后，这项资源将无法访问，其下级菜单和操作也可能不可用。确认保存？','确认访问范围',{type:'warning',confirmButtonText:'确认保存',cancelButtonText:'取消'})}catch{return}}
  busy.value=true;error.value=''
  try{await api('/admin/access/resources/'+encodeURIComponent(props.resourceId),{method:'PUT',body:JSON.stringify({...draft.value,rules:rules.value})});baseline.value=snapshot();ElMessage.success('授权已保存，下次请求按新规则校验');await auth.load();emit('saved');if(auth.can('permissions:read'))await load()}
  catch(e){error.value=(e as Error).message}finally{busy.value=false}
}
onMounted(load)
</script>
<template><section class="panel access-editor" v-loading="loading"><el-alert v-if="error" :title="error" type="error" :closable="false"/><template v-if="draft"><div class="access-editor-head"><div><h2>{{draft.name}}</h2><p>{{kindName}} · {{draft.id}}</p></div><el-tag :type="draft.enabled?'success':'info'" effect="plain">{{draft.enabled?'已启用':'已停用'}} · V{{draft.version}}</el-tag></div>
  <el-form label-position="top" :disabled="!auth.can('permissions:write')||busy"><div class="access-form-grid"><el-form-item label="显示名称"><el-input v-model="draft.name" maxlength="100"/></el-form-item><el-form-item label="资源最低安全等级"><el-input-number v-model="draft.minLevel" :min="0" :max="100" :precision="0" controls-position="right" aria-label="资源最低安全等级"/></el-form-item><el-form-item label="资源状态"><el-switch v-model="draft.enabled" active-text="启用"/></el-form-item></div>
  <div class="access-section-title"><h3>授权范围 <span class="muted">{{rules.length}} 条</span></h3><el-button v-if="auth.can('permissions:write')" @click="rules.push({subjectType:'DEPARTMENT',subjectId:'',includeDescendants:false,minLevel:0,maxLevel:100})">＋ 添加授权</el-button></div>
  <div class="access-explain">同一条规则内，同时满足授权对象和安全等级才生效；多条规则满足任意一条即可。{{draft.parentId?'此项还需满足上级菜单授权。':'安全等级高不会自动获得未授权的资源。'}}<br>“人力资源”用于指定员工；“所有人”仅包含本系统已登录、有效的员工。</div>
  <div class="access-rules"><div v-for="(rule,index) in rules" :key="index" class="access-rule"><div class="access-rule-top"><span>授权规则 {{String(index+1).padStart(2,'0')}}</span><el-button v-if="auth.can('permissions:write')" link type="danger" :aria-label="'移除授权规则 '+(index+1)" @click="rules.splice(index,1)">移除</el-button></div><div class="access-rule-fields"><div><label>授权类型</label><el-select v-model="rule.subjectType" aria-label="授权类型" @change="changeType(rule)"><el-option v-for="type in types" :key="type.id" :value="type.id" :label="type.name"/></el-select></div><div><label>{{rule.subjectType==='USER'?'选择员工':'授权对象'}}</label><el-select v-model="rule.subjectId" filterable placeholder="请选择授权对象" aria-label="授权对象" :disabled="rule.subjectType==='ALL'"><el-option v-for="item in choices(rule.subjectType)" :key="item.id" :label="item.name" :value="item.id"/></el-select></div></div><div class="access-rule-bottom"><div class="access-levels"><span>安全等级</span><el-input-number v-model="rule.minLevel" :min="0" :max="100" :precision="0" controls-position="right" aria-label="规则最低等级"/><span>至</span><el-input-number v-model="rule.maxLevel" :min="0" :max="100" :precision="0" controls-position="right" aria-label="规则最高等级"/></div><el-checkbox v-if="['DEPARTMENT','BRANCH'].includes(rule.subjectType)" v-model="rule.includeDescendants">包含下级组织</el-checkbox></div></div><el-empty v-if="!rules.length" description="尚无授权规则；保存后默认拒绝访问" :image-size="70"/></div></el-form>
  <div class="access-save-bar"><small>保存即生效 · 调整前后留痕审计</small><div><el-button :disabled="busy" @click="load">重新加载</el-button><el-button v-if="auth.can('permissions:write')" type="primary" :loading="busy" data-audit="save" @click="save">保存授权</el-button></div></div>
</template></section></template>
