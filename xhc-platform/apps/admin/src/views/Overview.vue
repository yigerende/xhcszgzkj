<script setup lang="ts">
import ManagementLink from "../../../../packages/shared/ManagementLink.vue"
import {ref,onMounted,computed,defineAsyncComponent} from 'vue'
import {managementPath} from '../../../../packages/shared/management'
import {useRoute} from 'vue-router'
import {useAuth} from '../../../../packages/shared/auth'
const auth=useAuth(),route=useRoute()
const showSystemPlan=computed(()=>!route.meta.management&&route.query.view==='system-plan')
const SystemPlan=defineAsyncComponent(()=>import('./SystemPlan.vue'))
import {api,formatDate} from '../../../../packages/shared/api'
import {templates,portalUrl} from '../../../../packages/shared/catalog'
import Icon from '../../../../packages/shared/Icon.vue'
const data=ref<any>(null),events=ref<any[]>([]),error=ref('')
import {adminPagePermission} from '../../../../packages/shared/access'
const entries=computed(()=>[{name:'门户配置',desc:'调整布局、卡片与岗位门户',path:'/portals',icon:'monitor'},{name:'组织与人员',desc:'维护部门、人员与组织关系',path:'/organization',icon:'users'},{name:'角色与权限',desc:'管理身份与业务访问范围',path:'/permissions',icon:'shield'},{name:'流程管理',desc:'维护审批流程与处理任务',path:'/workflows',icon:'flow'},{name:'建模管理',desc:'设计业务对象、表单与列表',path:'/models',icon:'form'},{name:'应用与菜单',desc:'设置应用入口与可见范围',path:'/navigation',icon:'grid'}].filter(e=>!adminPagePermission[e.path]||auth.can(adminPagePermission[e.path]!)))
const actions:Record<string,string>={'permissions:save':'保存资源授权规则','user:access':'调整人员访问属性','position:create':'新增组织岗位','org:create':'新增组织部门','form:save':'保存表单配置','workflow:start':'提交业务申请','workflow:approved':'通过申请审批','workflow:rejected':'拒绝申请审批'}
onMounted(async()=>{if(showSystemPlan.value)return;try{[data.value,events.value]=await Promise.all([api('/admin/overview'),auth.user?.permissions.includes('audit:read')?api('/admin/audit?humanOnly=true'):Promise.resolve([])])}catch(e){error.value=(e as Error).message}})
</script>
<template><SystemPlan v-if="showSystemPlan"/><template v-else><div class="ep-page-head"><div><h1>管理总览</h1></div><div class="page-actions"><a v-if="!route.meta.management" class="btn" href="/?view=system-plan" target="_blank" rel="noopener" data-audit="preview" aria-label="系统建设方案（新窗口打开）"><Icon name="file"/>系统建设方案</a><a class="btn" :href="portalUrl"><Icon name="monitor"/>查看员工门户</a></div></div><el-alert v-if="error" :title="error" type="error"/>
  
  <div class="ep-admin-stats"><div><span>工作门户<Icon name="monitor"/></span><strong>{{data?.portals ?? '—'}}</strong><small>{{data?.publishedPortals ?? '—'}} 个已启用门户</small></div><div><span>组织成员<Icon name="users"/></span><strong>{{data?.users ?? '—'}}</strong><small>{{data?.orgUnits ?? '—'}} 个组织节点</small></div><div><span>活动业务流程<Icon name="flow"/></span><strong>{{data?.workflows ?? '—'}}</strong><small>{{data?.draftWorkflows ?? '—'}} 个待启用 · {{data?.pendingWorkflows ?? '—'}} 条办理中</small></div><div><span>业务模型<Icon name="form"/></span><strong>{{data?.models ?? '—'}}</strong><small>{{data?.publishedModels ?? '—'}} 个已发布模型</small></div></div>
  <div class="ep-admin-overview-grid"><section class="panel"><header class="ep-card-head"><h2>常用配置</h2></header><div class="ep-admin-entries"><ManagementLink v-for="entry in entries" :key="entry.path" :to="entry.path"><span><Icon :name="entry.icon"/></span><div><h3>{{entry.name}}</h3><p>{{entry.desc}}</p></div><Icon name="chevronRight"/></ManagementLink></div></section><section class="panel"><header class="ep-card-head"><h2>最近操作记录</h2><ManagementLink v-if="auth.user?.permissions.includes('audit:read')" class="ep-more" to="/audit">查看日志<Icon name="chevronRight"/></ManagementLink></header><div class="ep-activity-list"><div v-for="event in events.slice(0,3)" :key="event.id"><i/><b>{{event.summary||actions[event.action]||event.action}}</b><p>{{formatDate(event.created_at)}} · {{event.actor_name||event.actor}}</p></div><div v-if="!events.length" class="ep-empty">{{auth.user?.permissions.includes('audit:read')?'暂无操作记录':'审计记录需要单独授权'}}</div></div></section></div>
  <section class="panel"><header class="ep-card-head"><h2>岗位门户概览</h2><span class="ep-widget-status">设计预设</span></header><div class="ep-portal-overview"><button v-for="t in templates" :key="t.id" @click="$router.push(route.meta.management?managementPath('/portals?template='+t.id):'/portals?template='+t.id)"><div class="ep-mini-layout" :class="t.id"><i/><span/><b/><em/><small/></div><h3>{{t.name}}</h3><p>6 个内容组件 · 配置预览</p><span>查看配置 <Icon name="arrowRight"/></span></button></div></section>
</template></template>
