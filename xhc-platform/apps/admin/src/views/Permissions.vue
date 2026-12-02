<script setup lang="ts">
import PermissionContentPreview from "../components/PermissionContentPreview.vue"
import ServerTable from "../components/ServerTable.vue"
const listRevision=ref(0)
import {useRoute} from 'vue-router'
import {ref,watch} from 'vue'
import {ElMessage} from 'element-plus'
import {api} from '../../../../packages/shared/api'
import {useAuth} from '../../../../packages/shared/auth'
import {menuDescendants} from '../../../../packages/shared/menu-tree'
import AccessWorkspace from '../components/AccessWorkspace.vue'
import RoleDirectory from '../components/RoleDirectory.vue'
const route=useRoute()
const auth=useAuth(),tab=ref('functions'),options=ref<any>({users:[],units:[],roles:[],positions:[]}),error=ref('')
const edit=ref<any>(null),dialog=ref(false),busy=ref(false),preview=ref<any>(null),previewOpen=ref(false),previewBusy=ref(false)
const diagnosisQuery=ref('')
let previewSequence=0
watch([tab,listRevision],async ([current],_,onCleanup)=>{
  error.value=''
  if(current!=='people')return
  const request=new AbortController()
  onCleanup(()=>request.abort())
  try{
    const result=await api('/admin/access/options',{signal:request.signal})
    if(!request.signal.aborted)options.value=result
  }catch(e){if(!request.signal.aborted)error.value=(e as Error).message}
})
function open(user:any){edit.value=JSON.parse(JSON.stringify(user));dialog.value=true}
async function save(){busy.value=true;try{await api('/admin/access/users/'+encodeURIComponent(edit.value.username),{method:'PUT',body:JSON.stringify(edit.value)});dialog.value=false;ElMessage.success('人员访问属性已更新');await auth.load();if(auth.can('permissions:read'))listRevision.value++}catch(e){ElMessage.error((e as Error).message)}finally{busy.value=false}}
async function showPreview(user:any){const sequence=++previewSequence;previewOpen.value=true;previewBusy.value=true;preview.value=null;try{const result=await api('/admin/access/preview/'+encodeURIComponent(user.username));if(sequence===previewSequence)preview.value=result}catch(e){ElMessage.error((e as Error).message)}finally{if(sequence===previewSequence)previewBusy.value=false}}
</script>
<template><div class="ep-page-head"><div><h1>角色与权限</h1><p>按部门、分部、所有人、指定员工、角色和岗位授权，结合安全等级生效。</p></div><el-tag effect="plain">统一访问控制</el-tag></div><el-alert v-if="error" :title="error" type="error"/><div class="ep-filter-tabs access-tabs"><button :class="{active:tab==='functions'}" @click="tab='functions'">功能授权</button><button :class="{active:tab==='people'}" @click="tab='people'">人员等级与岗位</button><button :class="{active:tab==='roles'}" @click="tab='roles'">角色管理</button></div>
<AccessWorkspace v-if="tab==='functions'" :initial-resource-id="typeof route.query.resource==='string'?route.query.resource:undefined"/>
<section v-if="tab==='people'" class="panel ep-data-panel"><div class="ep-data-head"><h2>人员访问属性</h2><span class="muted">安全等级 0–100 · 岗位支持多选</span></div><ServerTable endpoint="/admin/lists/access-users" :refresh="listRevision"><el-table-column label="员工" min-width="150"><template #default="{row}"><b>{{row.displayName}}</b><div class="muted">{{row.username}} {{row.enabled?'':'· 已停用'}}</div></template></el-table-column><el-table-column prop="department" label="所属组织" min-width="130"/><el-table-column label="安全等级" width="110"><template #default="{row}"><span class="access-level-tag">{{row.securityLevel}}</span></template></el-table-column><el-table-column label="角色 / 岗位" min-width="190"><template #default="{row}"><div>{{row.roles.map((id:string)=>options.roles.find((r:any)=>r.id===id)?.name||id).join('、')||'未分配角色'}}</div><span class="muted">{{row.positions.map((id:string)=>options.positions.find((p:any)=>p.id===id)?.name||id).join('、')||'未分配岗位'}}</span></template></el-table-column><el-table-column label="操作" width="180"><template #default="{row}"><el-button link type="primary" @click="showPreview(row)">权限预览</el-button><el-button v-if="auth.can('permissions:write')" link type="primary" @click="open(row)">调整</el-button></template></el-table-column></ServerTable><div class="access-explain" style="margin-top:20px">等级只参与访问判断，不会自动授予管理权限。岗位在“组织与人员”中维护；员工调岗、调级或角色变更后，下次请求即按新范围校验。</div></section>
<RoleDirectory v-if="tab==='roles'"/>
<el-dialog v-model="dialog" title="调整人员访问属性" width="min(570px,94vw)" :close-on-click-modal="false"><template v-if="edit"><p class="access-explain">{{edit.displayName}} · {{edit.username}}<br>保存后的组织、等级、角色和岗位差异会写入审计。</p><el-form label-position="top" :disabled="busy"><div class="access-profile-grid"><el-form-item label="所属组织"><el-select v-model="edit.orgId" filterable><el-option v-for="u in options.units" :key="u.id" :label="u.name+(u.enabled?'':'（已停用）')" :disabled="!u.enabled" :value="u.id"/></el-select></el-form-item><el-form-item label="人员安全等级"><el-input-number v-model="edit.securityLevel" :min="0" :max="100" :precision="0" aria-label="人员安全等级"/></el-form-item></div><el-form-item label="所属角色"><el-select v-model="edit.roles" multiple style="width:100%"><el-option v-for="role in options.roles" :key="role.id" :label="role.name+(role.enabled?'':'（已停用）')" :disabled="!role.enabled" :value="role.id"/></el-select></el-form-item><el-form-item label="任职岗位（首项为主岗）"><el-select v-model="edit.positions" multiple filterable style="width:100%" placeholder="选择岗位，可兼任多个岗位"><el-option v-for="p in options.positions" :key="p.id" :label="p.name+' · '+p.department+(p.enabled?'':'（已停用）')" :disabled="!p.enabled" :value="p.id"/></el-select></el-form-item></el-form></template><template #footer><el-button @click="dialog=false">取消</el-button><el-button type="primary" :loading="busy" @click="save">保存人员属性</el-button></template></el-dialog>
<el-drawer v-model="previewOpen" title="员工实际权限预览" size="min(960px,100vw)"><div v-loading="previewBusy" style="min-height:200px"><template v-if="preview"><p class="access-explain">账号 {{preview.username}} · 按当前已保存规则计算<br>选择某部门授权，不代表自动获得该部门全部业务数据。</p><section class="access-preview"><h3>可访问的前台导航</h3><div v-for="top in preview.menus.filter((m:any)=>m.kind==='TOP_MENU')" :key="top.id" style="margin:16px 0"><b>{{top.name}}</b><p style="margin-top:10px"><el-tag v-for="child in menuDescendants(preview.menus,top.id)" :key="child.id">{{child.name}}</el-tag></p></div><el-empty v-if="!preview.menus.length" description="暂无可访问菜单"/></section><section class="access-preview"><h3>为什么能看 / 不能看</h3><el-input v-model="diagnosisQuery" placeholder="搜索菜单、功能名称或标识" clearable/><div style="max-height:360px;overflow:auto"><p v-for="d in (preview.diagnostics||[]).filter((d:any)=>(d.name+' '+d.id).includes(diagnosisQuery))" :key="d.id" style="font-size:12px;line-height:1.8;border-bottom:1px solid #edf1f7;padding:8px 0"><b>{{d.name}}</b> · {{d.allowed?'通过':'受限'}}<br>{{d.reason}}</p></div><p class="muted">此处解释菜单及功能授权。业务行与字段范围仍按对应模型权限执行，不会代员工读取业务记录。</p></section><PermissionContentPreview v-if="auth.can('models:read')||auth.can('portals:manage')" :username="preview.username"/><section class="access-preview"><h3>有效功能权限</h3><el-tag v-for="permission in preview.permissions.filter((p:string)=>!p.startsWith('menu:'))" :key="permission" type="info">{{permission}}</el-tag></section></template></div></el-drawer>
</template>
