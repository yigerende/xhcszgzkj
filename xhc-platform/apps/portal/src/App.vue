<script setup lang="ts">
import PortalDashboard from '../../../packages/shared/PortalDashboard.vue'
import WorkspaceTabs from '../../../packages/shared/WorkspaceTabs.vue'
import RequestRecovery from '../../../packages/shared/RequestRecovery.vue'
import {embeddedModelPage} from '../../../packages/shared/model-page-frame'
import {systemThemeSuite} from '../../../packages/shared/system-theme'
import NavigationPending from '../../../packages/shared/NavigationPending.vue'
import TopModuleNavigation from '../../../packages/shared/TopModuleNavigation.vue'
import PortalMenuTree from '../../../packages/shared/PortalMenuTree.vue'
import {rootMenu,menuDescendants} from '../../../packages/shared/menu-tree'
import ActivityNotice from '../../../packages/shared/ActivityNotice.vue'
import { watch, computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuth } from '../../../packages/shared/auth'
import Login from '../../../packages/shared/Login.vue'
import Logo from '../../../packages/shared/Logo.vue'
import HeaderTools from '../../../packages/shared/HeaderTools.vue'
import AssistantEntry from './components/AssistantEntry.vue'
import { adminUrl } from '../../../packages/shared/catalog'
import {useMenuAccess,pendingNavigation} from '../../../packages/shared/access'
import NoAccess from '../../../packages/shared/NoAccess.vue'
import Icon from '../../../packages/shared/Icon.vue'
const auth=useAuth(),route=useRoute(),{menus,tops,target,firstPath}=useMenuAccess()
const navigationMenus=computed(()=>menus.value.filter(menu=>!menu.displayArea||menu.displayArea==='NAVIGATION'))
const assistantEntry=computed(()=>menus.value.find(menu=>menu.pageKey==='assistant'))
const headerTops=computed(()=>{
  const entry=assistantEntry.value,root=rootMenu(menus.value,entry?.id)
  return tops.value.filter(menu=>{
    if(menu.displayArea&&menu.displayArea!=='NAVIGATION')return false
    if(menu.id===entry?.id)return false
    if(menu.id!==root?.id)return true
    // Preserve other configured pages if the assistant is moved into a shared module.
    return !!menu.path||menuDescendants(menus.value,menu.id).some(child=>child.path&&child.id!==entry?.id)
  })
})
const positionRoot='menu:position-portals'
const positionChoices=computed(()=>navigationMenus.value.filter(m=>m.parentId===positionRoot&&m.pageKey?.startsWith('portal:')&&m.path))
const choosePosition=computed(()=>positionChoices.value.length>1)
const modern=computed(()=>systemThemeSuite.value!=='current')
const portalMenu=computed(()=>route.path==='/'&&route.query.portal?menus.value.find(m=>m.pageKey==='portal:'+route.query.portal):undefined)
const current=computed(()=>portalMenu.value||menus.value.find(m=>m.path===route.path))
const desktopPortal=computed(()=>current.value ? auth.user?.desktopPortals?.[current.value.id] : undefined)
const activeMenuId=computed(()=>route.path==='/'&&route.query.portal?portalMenu.value?.id:current.value?.id)
const moduleId=computed(()=>rootMenu(menus.value,current.value?.id)?.id)
const parent=computed(()=>tops.value.find(m=>m.id===moduleId.value))
const fullWidthPortal=computed(()=>route.path==='/'||moduleId.value===positionRoot)
function headerTarget(id:string){
  if(id==='menu:home'&&menus.value.some(m=>m.path==='/'))return '/'
  return target(id)
}
const workflowDocument=computed(()=>(route.path==='/manage/workflows'&&['flow-preview','flow-test'].includes(String(route.query.view)))||['/requests','/requests/tasks','/requests/handled','/requests/new'].includes(route.path)&&!!(route.query.run||route.query.decision||(route.path==='/requests/new'&&route.query.flow)))
const hasModuleNav=computed(()=>!!current.value&&!fullWidthPortal.value&&route.path!=='/assistant'&&!route.query.run&&!route.query.decision)
const moduleNavPreferences=ref<Record<string,boolean>>({})
const moduleNavExpanded=computed(()=>{
  if(!moduleId.value)return false
  return moduleNavPreferences.value[moduleId.value]??true
})
function toggleModuleNav(){
  if(moduleId.value)moduleNavPreferences.value[moduleId.value]=!moduleNavExpanded.value
}
watch(()=>auth.user?.username,()=>{moduleNavPreferences.value={}})
document.body.classList.add('ep-mode','ep-portal')
watch(()=>[route.path,auth.user],()=>document.body.classList.toggle('assistant-mode',route.path==='/assistant'&&!!current.value),{immediate:true})
</script>
<template><RequestRecovery/><NavigationPending v-if="workflowDocument||embeddedModelPage"/>
  <ActivityNotice/>
  <div v-if="!auth.ready" class="ep-loading">正在连接工作空间…</div><Login v-else-if="!auth.user"/>
  <main v-else-if="embeddedModelPage" class="model-page-frame"><router-view v-if="current||route.path==='/no-access'"/><NoAccess v-else/></main>
  <main v-else-if="workflowDocument" class="ep-workflow-document" :inert="!!pendingNavigation" :aria-busy="!!pendingNavigation"><router-view v-if="current"/><NoAccess v-else/></main>
  <div v-else class="app-shell" :class="{'system-modern-shell':modern}"><div class="app-main">
    <header class="topbar"><div id="ep-header"><router-link :to="firstPath" class="ep-portal-brand"><span><Logo/></span><b>芯华超<small>数字工作空间</small></b></router-link><TopModuleNavigation :menus="headerTops" :active="moduleId" :target="headerTarget" :choice-root="positionRoot" :choices="positionChoices" :show-choices="choosePosition" :selected="activeMenuId"/><HeaderTools><template #before-search><AssistantEntry v-if="assistantEntry?.path" :to="assistantEntry.path"/></template></HeaderTools></div></header>
    <WorkspaceTabs :home="firstPath" :hide-strip="fullWidthPortal"/>
    <div class="ep-portal-body" :class="{'full-width-portal':fullWidthPortal,'has-module-nav':hasModuleNav,'is-module-nav-open':hasModuleNav&&moduleNavExpanded}">
      <NavigationPending local/>
      <template v-if="hasModuleNav">
        <button type="button" class="ep-module-toggle" data-audit="layout" :aria-expanded="moduleNavExpanded" aria-controls="portal-module-navigation" :aria-label="moduleNavExpanded?'收起左侧菜单':'展开左侧菜单'" :title="moduleNavExpanded?'收起左侧菜单':'展开左侧菜单'" @click="toggleModuleNav"><Icon name="chevronRight"/></button>
        <aside v-show="moduleNavExpanded" id="portal-module-navigation" class="ep-module-nav" aria-label="当前模块菜单"><div class="ep-module-title"><Icon :name="parent?.icon||'grid'"/><b>{{parent?.name}}</b></div><small>工作导航</small><router-link v-if="parent?.path" :to="parent.path" :class="{active:current?.id===parent.id}"><Icon :name="parent.icon"/><span>{{parent.name}}</span></router-link><PortalMenuTree v-if="parent" :menus="navigationMenus" :parent-id="parent.id" :current-id="activeMenuId"/><div class="ep-module-foot"><Icon name="shield"/><span>工作空间<small>安全等级 {{auth.user.securityLevel}}</small></span></div></aside>
      </template>
      <main id="content" :inert="!!pendingNavigation" :aria-busy="!!pendingNavigation"><template v-if="desktopPortal!==undefined"><PortalDashboard v-if="desktopPortal" :key="desktopPortal" :portal-id="desktopPortal"/><NoAccess v-else/></template><router-view v-else-if="current||route.path==='/no-access'"/><NoAccess v-else/></main>
    </div>
    <footer v-if="route.path!=='/assistant'" class="app-footer"><span>芯华超科技 · 数字工作空间</span><span>本地开发环境 <a v-if="auth.can('ROLE_ADMIN')&&adminUrl" :href="adminUrl" target="_blank" rel="noopener noreferrer">管理后台 ↗</a></span></footer>
  </div></div>
</template>

<style>.ep-mode .ep-workflow-document{min-height:100dvh;width:100%;margin:0;padding:0;background:#f3f5f9}.ep-workflow-document .flow-page-state{margin:24px}</style>

<style>
.ep-portal .ep-portal-body.full-width-portal>#content>.ep-portal-page{width:100%;max-width:none!important;box-sizing:border-box}
</style>
<style>.model-page-frame{min-width:0;padding:16px;background:#f8fafc}.model-page-frame.mobile{padding:10px}.model-page-frame .mw{max-width:none;margin:0}.model-page-frame .mw-heading{padding-top:4px}.model-page-frame .ep-portal-container{max-width:none;margin:0}</style>

<style>
@media(max-width:800px){
 .ep-portal .app-main>.topbar:has(+.workspace-tabs),
 .ep-portal .app-main>.topbar:has(+.workspace-tabs) #ep-header{height:auto;min-height:0}
}
</style>
