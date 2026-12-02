<script setup lang="ts">
import {computed,ref,onMounted} from 'vue'
import {api} from '../../../../packages/shared/api'
import catalog from '../../../../packages/shared/crm-catalog.json'
import ManagementLink from '../../../../packages/shared/ManagementLink.vue'
import AccessWorkspace from './AccessWorkspace.vue'
const workspace=ref<InstanceType<typeof AccessWorkspace>>()
async function canLeave(){return await workspace.value?.canLeave()??true}
async function change(target:'section'|'object'|'sensitive'|'sharing',value:string){if(await canLeave())({section,object,sensitive,sharing})[target].value=value}
defineExpose({canLeave})
const section=ref('operations'),object=ref('customers'),person=ref(''),people=ref<any[]>([]),preview=ref<any>(),busy=ref(false),error=ref('')
const sections=[{id:'operations',label:'业务操作'},{id:'scope',label:'数据范围'},{id:'sensitive',label:'敏感字段'},{id:'sharing',label:'交接与协作'},{id:'preview',label:'员工权限预览'}]
const sensitive=ref('contact'),sharing=ref('share')
const prefix=computed(()=>section.value==='scope'?'crm:scope:':section.value==='sensitive'?'crm:'+sensitive.value+':':section.value==='sharing'?'crm:'+sharing.value:'crm:'+object.value+':')
const grants=computed(()=>new Set<string>(preview.value?.permissions||[])),has=(id:string)=>grants.value.has(id)
const scope=(op:string)=>has('crm:scope:all:'+op)?'全公司（仍受安全等级约束）':has('crm:scope:department:'+op)?'本人、协作与本部门':'本人及明确授权的协作记录'
const actions=[{id:'read',name:'查看'},{id:'create',name:'新增'},{id:'edit',name:'修改'},{id:'archive',name:'归档'},{id:'export',name:'导出'}]
let sequence=0
async function inspect(){const n=++sequence;preview.value=undefined;error.value='';if(!person.value)return;busy.value=true;try{const result=await api('/admin/access/preview/'+encodeURIComponent(person.value));if(n===sequence)preview.value=result}catch(e){if(n===sequence)error.value=(e as Error).message}finally{if(n===sequence)busy.value=false}}
onMounted(async()=>{try{people.value=(await api('/admin/access/options')).users.filter((u:any)=>u.enabled)}catch(e){error.value=(e as Error).message}})
</script>
<template>
 <section class="crm-permissions">
  <header class="panel crm-permission-intro"><h2>CRM 权限管理</h2><p>先授权菜单和业务操作，再设置数据范围及敏感字段。PC、手机、浏览框、搜索、统计和导出共用服务端权限。</p><div class="crm-permission-steps"><span>01 菜单可见</span><span>02 操作允许</span><span>03 数据可及</span><span>04 字段可读写</span></div><ManagementLink to="/navigation">配置 CRM 菜单可见范围 →</ManagementLink></header>
  <nav class="crm-permission-tabs" aria-label="CRM 权限类别"><button v-for="s in sections" :key="s.id" :class="{active:section===s.id}" @click="change('section',s.id)">{{s.label}}</button></nav>
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <template v-if="section!=='preview'">
   <div class="crm-permission-filter">
    <template v-if="section==='operations'"><label>业务对象</label><el-select :model-value="object" @change="(v:string)=>change('object',v)" aria-label="权限业务对象"><el-option v-for="o in catalog" :key="o.key" :label="o.name" :value="o.key"/></el-select><p>查看、新增、修改、归档与导出分别授权；归档保留业务历史。</p></template>
    <p v-else-if="section==='scope'">不授予额外范围时仅处理本人及协作记录。“本部门”指员工当前所属部门；查看和编辑分别设置。授权某部门使用功能，不等于授予该部门全部客户。</p>
    <template v-else-if="section==='sensitive'"><el-radio-group :model-value="sensitive" @change="(v:any)=>change('sensitive',String(v))"><el-radio-button value="contact">电话与邮箱</el-radio-button><el-radio-button value="financial">金额与财务</el-radio-button></el-radio-group><p>读取与编辑独立授权；未授权字段在返回数据与导出中移除。当前按两类敏感字段控制。</p></template>
    <template v-else><el-select :model-value="sharing" @change="(v:string)=>change('sharing',v)" aria-label="协作权限类别"><el-option label="客户协作权限" value="share"/><el-option label="转移负责人及公海" value="transfer"/><el-option label="领取公海客户" value="claim"/><el-option label="客户导入" value="import"/><el-option label="客户合并" value="merge"/></el-select><p>协作权限在具体客户详情维护，可选择只读或可编辑。协作人员仍需对应业务及字段授权。</p></template>
   </div>
   <AccessWorkspace ref="workspace" :key="prefix" :prefix="prefix" heading="当前类别的权限项"/>
  </template>
  <section v-else class="panel crm-permission-preview" v-loading="busy">
   <h3>按当前保存的规则预览员工</h3><el-select v-model="person" filterable placeholder="选择员工" aria-label="预览 CRM 员工" @change="inspect"><el-option v-for="u in people" :key="u.username" :label="u.displayName+' · '+u.department" :value="u.username"/></el-select>
   <template v-if="preview"><div class="crm-scope-cards"><article><span>可查看数据</span><b>{{scope('read')}}</b></article><article><span>可修改数据</span><b>{{scope('edit')}}</b></article><article><span>敏感字段读取</span><b>{{[has('crm:contact:read')?'联系方式':'',has('crm:financial:read')?'财务金额':''].filter(Boolean).join('、')||'均未授权'}}</b></article></div><p>下表是有效功能授权。实际记录还需通过负责人、协作、安全等级、公海和审批状态检查。</p><el-table :data="catalog"><el-table-column prop="name" label="业务对象" min-width="140"/><el-table-column v-for="a in actions" :key="a.id" :label="a.name" min-width="82"><template #default="{row}"><el-tag :type="has('crm:'+row.key+':'+a.id)?'success':'info'" effect="plain">{{has('crm:'+row.key+':'+a.id)?'允许':'未授权'}}</el-tag></template></el-table-column></el-table><h3>具体限制原因</h3><ul class="crm-permission-reasons"><li v-for="d in preview.diagnostics.filter((d:any)=>d.id.startsWith('crm:')&&!d.allowed)" :key="d.id"><b>{{d.name}}</b><span>{{d.reason}}</span></li></ul></template>
  </section>
 </section>
</template>
<style scoped>
.crm-permissions{min-width:0}.crm-permission-intro{padding:24px}.crm-permission-intro h2{margin:0 0 10px;font-size:20px}.crm-permission-intro p,.crm-permission-filter p,.crm-permission-preview p{color:var(--muted);font-size:13px;line-height:1.8}.crm-permission-intro a{font-size:13px;color:var(--primary)}.crm-permission-steps{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}.crm-permission-steps span{background:var(--soft);padding:10px 16px;border-radius:8px;font-size:13px}.crm-permission-tabs{display:flex;flex-wrap:wrap;gap:6px;margin:22px 0 16px}.crm-permission-tabs button{background:transparent;border:0;padding:11px 18px;border-radius:8px;font:inherit;color:var(--muted);cursor:pointer}.crm-permission-tabs .active{background:var(--soft);color:var(--primary);font-weight:600}.crm-permission-filter{margin:12px 0 20px}.crm-permission-filter label{margin-right:12px}.crm-permission-filter .el-select,.crm-permission-preview>.el-select{width:260px;max-width:100%}.crm-permission-preview{padding:24px}.crm-scope-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:24px 0}.crm-scope-cards article{background:var(--soft);padding:18px;border-radius:12px}.crm-scope-cards span{display:block;color:var(--muted);font-size:12px;margin-bottom:10px}.crm-scope-cards b{font-size:14px;line-height:1.7}.crm-permission-reasons{max-height:320px;overflow:auto;list-style:none;padding:0}.crm-permission-reasons li{display:flex;gap:16px;justify-content:space-between;padding:12px 0;border-bottom:1px solid var(--line);font-size:12px}.crm-permission-reasons span{color:var(--muted)}
</style>
