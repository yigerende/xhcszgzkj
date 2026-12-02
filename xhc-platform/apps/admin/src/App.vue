<script setup lang="ts">
import WorkspaceTabs from '../../../packages/shared/WorkspaceTabs.vue'
import RequestRecovery from '../../../packages/shared/RequestRecovery.vue'
import {systemThemeSuite} from '../../../packages/shared/system-theme'
import NavigationPending from '../../../packages/shared/NavigationPending.vue'
import ActivityNotice from '../../../packages/shared/ActivityNotice.vue'
import {ref,watch,computed} from 'vue'
import {useRoute} from 'vue-router'
import {canAdminPage,pendingNavigation} from '../../../packages/shared/access'
import NoAccess from '../../../packages/shared/NoAccess.vue'
import {useAuth} from '../../../packages/shared/auth'
import {adminGroups,portalUrl} from '../../../packages/shared/catalog'
import Login from '../../../packages/shared/Login.vue'
import Logo from '../../../packages/shared/Logo.vue'
import Icon from '../../../packages/shared/Icon.vue'
import HeaderTools from '../../../packages/shared/HeaderTools.vue'
const auth=useAuth(),route=useRoute(),navOpen=ref(false)
const visibleGroups=computed(()=>adminGroups.map(g=>({...g,items:g.items.filter(i=>canAdminPage(i.path,auth.can))})))
const modern=computed(()=>systemThemeSuite.value!=='current')
document.body.classList.add('ep-mode','ep-admin')
watch(navOpen,v=>document.body.classList.toggle('nav-open',v))
watch(()=>route.path,()=>navOpen.value=false)
const pageAllowed=computed(()=>canAdminPage(route.path,auth.can))
const standalone=computed(()=>typeof route.query.view==='string'&&(route.query.view===route.meta.standaloneView||(Array.isArray(route.meta.standaloneViews)&&route.meta.standaloneViews.includes(route.query.view))))
function active(path:string){const selected=pendingNavigation.value||route.path;return selected===path||(path==='/models'&&selected==='/forms')}
</script>
<template><RequestRecovery/><NavigationPending v-if="standalone"/>
  <ActivityNotice/>
  <div v-if="!auth.ready" class="ep-loading">正在连接管理中心…</div><Login v-else-if="!auth.user" admin/><el-result v-else-if="!auth.user.permissions.includes('ROLE_ADMIN')" icon="warning" title="当前账号没有管理权限" sub-title="请使用管理员账号登录管理中心"><template #extra><el-button @click="auth.logout">切换账号</el-button></template></el-result>
  <main v-else-if="standalone" :inert="!!pendingNavigation" :aria-busy="!!pendingNavigation"><router-view v-if="pageAllowed"/><NoAccess v-else/></main>
  <div v-else class="app-shell" :class="{'flow-document-shell':!!route.query.run,'system-modern-shell':modern}"><aside v-if="!route.query.run" class="sidebar" aria-label="管理导航"><div><router-link class="ep-admin-brand" to="/"><span><Logo/></span><b>芯华超<small>管理控制台</small></b></router-link></div><div class="ep-admin-company"><Icon name="building"/><span>芯华超科技</span><Icon name="chevronDown"/></div><nav id="navigation"><template v-for="group in visibleGroups" :key="group.name"><div class="ep-nav-group">{{group.name}}</div><router-link v-for="item in group.items" :key="item.path" :to="item.path" class="ep-admin-nav" :class="{active:active(item.path),'ep-admin-child':'parentPath' in item}"><Icon :name="item.icon"/>{{item.name}}</router-link></template></nav><div class="ep-sidebar-foot"><a v-if="portalUrl" :href="portalUrl"><Icon name="arrowRight"/>打开员工门户</a><span><i/>本地开发环境 <em>V0.1</em></span></div></aside><button class="nav-scrim" aria-label="关闭导航" @click="navOpen=false"/><div class="app-main"><header class="topbar"><div id="ep-header"><div class="ep-admin-header-left"><button class="icon-button mobile-menu" aria-label="打开后台导航" @click="navOpen=true"><Icon name="menu"/></button><span>管理控制台</span><i>/</i><b>{{route.meta.title}}</b></div><HeaderTools admin/></div></header><WorkspaceTabs v-if="!route.query.run" admin home="/"/><main id="content" style="position:relative" :inert="!!pendingNavigation" :aria-busy="!!pendingNavigation"><NavigationPending local/><router-view v-if="pageAllowed"/><NoAccess v-else/></main><footer class="app-footer"><span>芯华超科技 · 数字工作空间</span><span>本地开发环境 · 基础建设阶段</span></footer></div></div>
</template>

<style>.ep-admin .flow-document-shell .app-main{margin-left:0;width:100%}.ep-admin .flow-document-shell #content{max-width:none}</style>

<style>.ep-admin #navigation .ep-admin-nav.ep-admin-child{margin-left:22px;padding-left:22px;position:relative;font-size:13px}.ep-admin-child:before{content:"";position:absolute;left:5px;top:4px;bottom:4px;width:1px;background:var(--line,#dee7f4)}.ep-admin-child .icon{width:16px;height:16px}</style>
