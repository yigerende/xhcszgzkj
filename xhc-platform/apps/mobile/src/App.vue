<script setup lang="ts">
import GlobalSearch from '../../../packages/shared/GlobalSearch.vue'
import RequestRecovery from '../../../packages/shared/RequestRecovery.vue'
import {embeddedModelPage} from '../../../packages/shared/model-page-frame'
import {systemUrl} from '../../../packages/shared/system-addresses'
import ThemeToggle from '../../../packages/shared/ThemeToggle.vue'
import AssistantEntry from '../../../packages/shared/assistant/SystemEntry.vue'
import {useUnread} from '../../../packages/shared/useUnread'
import NavigationPending from '../../../packages/shared/NavigationPending.vue'
import { computed, provide, ref, watch } from 'vue'
import WorkbenchDock from './components/WorkbenchDock.vue'
import {currentDesk} from './workbench'
import { useRoute,useRouter } from 'vue-router'
import { showConfirmDialog, showToast } from 'vant'
import { useAuth } from '../../../packages/shared/auth'
import { activityProblem, retryActivity } from '../../../packages/shared/activity'
import Icon from '../../../packages/shared/Icon.vue'
import Logo from '../../../packages/shared/Logo.vue'
import Login from './views/Login.vue'
import MenuGrid from './components/MenuGrid.vue'
import NoAccess from './views/NoAccess.vue'
import { useMobileNavigation } from './navigation'

const router=useRouter(),auth = useAuth(), route = useRoute(), { page } = useMobileNavigation()
const {unread}=useUnread(true)
const accountOpen = ref(false), loggingOut = ref(false),appsOpen=ref(false),appSearch=ref('')
const assistantEntry=computed(()=>auth.user?.menus.find(m=>m.pageKey==='assistant'))
const workflowDocument=computed(()=>['/requests','/requests/tasks','/requests/handled','/requests/new'].includes(route.path)&&!!(route.query.run||route.query.decision||(route.path==='/requests/new'&&route.query.flow)))
const detailMode=computed(()=>!!(route.query.run||route.query.decision||route.query.record||route.query.flow))
const current = computed(() => route.path==='/'&&!!auth.user||auth.user?.menus.find(menu => menu.path === route.path) || auth.user?.applications?.find(app=>app.path===route.path))
const parentModule=computed(()=>{const menus=auth.user?.menus||[],selected=menus.find(m=>m.path===route.path);if(!selected||route.path.startsWith('/modules/'))return null;const byId=new Map(menus.map(m=>[m.id,m]));const ids=new Set<string>();let cursor:typeof selected|undefined=selected;while(cursor&&!ids.has(cursor.id)){ids.add(cursor.id);cursor=cursor.parentId?byId.get(cursor.parentId):undefined}return auth.user&&currentDesk(auth.user,(auth.user.applications||[]).filter(a=>ids.has(a.menuId)))||null})
const leafDock=computed(()=>parentModule.value&&!detailMode.value&&!/^(\/requests|\/manage)(\/|$)/.test(route.path)&&!Object.keys(route.query).some(k=>['scan','action','create','edit','new','metricWidget'].includes(k))&&(/^\/(crm|ledger|model-view)\//.test(route.path)||route.path==='/records')?parentModule.value:null)
function chooseDeskView(view:string){if(leafDock.value)void router.push({path:leafDock.value.path,query:view==='home'?{}:{view}})}
const showDeskNavigation=ref(false)
provide('toggleDeskChrome',()=>{showDeskNavigation.value=!showDeskNavigation.value})
watch(()=>route.fullPath,()=>{showDeskNavigation.value=false})
const desktopUrl = computed(()=>systemUrl('pc'))
watch(() => auth.user?.username, () => { accountOpen.value = false;appsOpen.value=false;appSearch.value='' })
watch(()=>route.fullPath,()=>{appsOpen.value=false;appSearch.value=''})
async function logout() {
  if (loggingOut.value) return
  try { await showConfirmDialog({ title: '退出登录', message: '确认退出当前工作账号？' }) } catch { return }
  loggingOut.value = true
  try { await auth.logout(); await router.replace('/') } catch (error) { showToast((error as Error).message) }
  finally { loggingOut.value = false }
}
</script>

<template><RequestRecovery/><NavigationPending/>
  <div v-if="!auth.ready" class="m-loading-screen"><van-loading vertical>正在连接工作空间</van-loading></div>
  <Login v-else-if="!auth.user"/>
  <main v-else-if="embeddedModelPage" class="model-page-frame mobile m-shell"><router-view v-if="current||route.path==='/no-access'"/><NoAccess v-else/></main>
  <div v-else class="m-shell" :class="{'show-desk-navigation':showDeskNavigation,'m-detail-mode':detailMode,'m-workflow-document':workflowDocument}">
    <header v-if="!workflowDocument" class="m-header"><router-link :to="page('home')?.path||'/'" class="m-brand" aria-label="返回工作台"><Logo/><div><strong>芯华超</strong><small>移动工作空间</small></div></router-link><AssistantEntry v-if="assistantEntry?.path" mobile :to="assistantEntry.path" class="m-assistant-entry"/><button class="m-app-launcher" aria-label="打开工作应用" :aria-expanded="appsOpen" @click="appsOpen=true"><Icon name="grid"/><span>应用</span></button><router-link v-if="auth.can('messages:read')" class="m-message-link" :to="auth.user.menus.find(m=>m.pageKey==='messages')?.path||'/messages'" aria-label="消息通知"><Icon name="bell"/><span v-if="unread">{{unread>99?'99+':unread}}</span></router-link><ThemeToggle/><button class="m-avatar" aria-label="打开我的账号" @click="accountOpen=true">{{auth.user.displayName.slice(0,1)}}</button></header>
    <main class="m-main" :class="{'m-leaf-dock':!!leafDock}"><router-link v-if="parentModule&&!detailMode&&!leafDock" :to="parentModule.path" class="m-module-return"><Icon name="chevronLeft"/>{{parentModule.name}}工作台</router-link><router-view v-if="current || route.path==='/no-access'" :key="route.path"/><NoAccess v-else/><WorkbenchDock v-if="leafDock" :app="leafDock" view="" :drawer="false" @select="chooseDeskView"/></main>
    <van-popup v-model:show="appsOpen" position="right" class="m-app-drawer" aria-label="工作应用目录"><header><div><h2>工作应用</h2></div><button aria-label="关闭工作应用" @click="appsOpen=false">×</button></header><GlobalSearch mobile/><van-search v-model="appSearch" placeholder="搜索业务、流程与服务" shape="round"/><div class="m-app-drawer-content"><MenuGrid :search="appSearch"/></div></van-popup>
    <van-popup v-model:show="accountOpen" position="bottom" round closeable safe-area-inset-bottom class="m-sheet" aria-label="我的账号">
      <h2>我的账号</h2><p class="m-muted">{{auth.user.displayName}} · {{auth.user.username}}</p>
      <van-cell-group inset><van-cell title="安全等级" :value="String(auth.user.securityLevel)"/><van-cell v-if="desktopUrl" title="电脑工作门户" is-link :url="desktopUrl"/></van-cell-group>
      <p class="m-help">电脑端与手机端共用账号、业务权限和操作记录。</p>
      <van-button block plain type="primary" :loading="loggingOut" @click="logout">退出登录</van-button>
    </van-popup>
  </div>
  <div v-if="activityProblem" class="m-audit-notice" role="status" data-audit-ignore>{{activityProblem}}<button @click="retryActivity">重试同步</button></div>
</template>

<style scoped>.m-message-link{margin-right:16px;position:relative;color:#6c83a9}.m-message-link span{position:absolute;top:-7px;right:-8px;background:#c87179;color:white;border:2px solid white;border-radius:10px;font-size:9px;padding:1px 4px}</style>

<style scoped>.m-app-launcher{margin-left:auto;margin-right:12px;display:flex;align-items:center;gap:5px;min-height:44px;padding:0 7px;background:transparent;border:0;color:#476c9e;font-size:12px}.m-app-launcher .icon{width:19px;height:19px}.m-app-drawer{width:min(100%,680px);height:100dvh;display:flex;flex-direction:column;padding:env(safe-area-inset-top) 20px env(safe-area-inset-bottom);background:#f5f7fb}.m-app-drawer>header{display:flex;justify-content:space-between;align-items:center;padding:26px 0 18px}.m-app-drawer>header small{font-size:9px;letter-spacing:2px;color:#8295af}.m-app-drawer>header h2{font-size:24px;margin:5px 0 0}.m-app-drawer>header button{background:white;border:1px solid #e0e8f2;border-radius:10px;width:44px;height:44px;font-size:26px;color:#637c9d}.m-app-drawer-content{flex:1;overflow:auto;padding-bottom:30px}.m-app-drawer :deep(.m-menu-group:first-child){margin-top:12px}@media(max-width:360px){.m-app-launcher{margin-right:5px;padding:0 4px}.m-message-link{margin-right:12px}.m-brand{gap:8px}.m-brand strong{font-size:18px}}</style>

<style scoped>.m-assistant-entry{margin-left:auto}.m-assistant-entry + .m-app-launcher{margin-left:0;margin-right:5px}.m-header{gap:3px}@media(max-width:360px){.m-app-launcher span{display:none}.m-message-link{margin-right:7px}.m-brand small{font-size:9px}.m-brand strong{font-size:17px}}
</style>

<style>.m-shell.m-workflow-document{max-width:none;padding:0;min-height:100dvh}.m-shell.m-workflow-document>.m-main{padding:0;max-width:none;margin:0}.m-workflow-document .flow-page-state{margin:16px}</style>

<style scoped>
@media(max-width:480px){.m-header{gap:2px;min-height:64px}.m-brand{flex-shrink:0;gap:8px}.m-brand strong{font-size:18px;white-space:nowrap}.m-brand small{display:none}.m-app-launcher{width:44px;min-width:44px;padding:0;justify-content:center}.m-app-launcher span{display:none}.m-assistant-entry+.m-app-launcher{margin-right:0}.m-message-link{margin-right:0;width:40px;min-width:40px;height:44px;display:grid;place-items:center}.m-avatar{flex-shrink:0}.m-assistant-entry{flex-shrink:0}}
/* Keep every header action reachable on narrow phones without widening the document. */
@media(max-width:360px){.m-header{padding-inline:12px}.m-header .m-brand{gap:0}.m-header .m-brand>div{display:none}.m-header .m-brand>svg{width:32px;height:32px}}
</style>

<style>.model-page-frame{min-width:0;padding:16px;background:#f8fafc}.model-page-frame.mobile{padding:10px}.model-page-frame .mw{max-width:none;margin:0}.model-page-frame .mw-heading{padding-top:4px}.model-page-frame .ep-portal-container{max-width:none;margin:0}</style>

<style>.model-page-frame.mobile.m-shell{max-width:none;min-height:0;margin:0;padding:10px}.m-shell .mw.mobile .mw-panel.mw-page-panel{padding:0}</style>

<style scoped>
.m-header .m-avatar,.m-header .m-message-link{width:44px;min-width:44px;height:44px;flex-shrink:0}.m-header .m-message-link{display:grid;place-items:center}
@media(max-width:480px){.m-header{padding-inline:16px}}
@media(max-width:360px){.m-header{padding-inline:12px}}
</style>

<style scoped>.m-main.m-leaf-dock{padding-bottom:calc(84px + env(safe-area-inset-bottom))}.m-module-return{display:inline-flex;gap:5px;align-items:center;min-height:40px;margin-bottom:8px;color:var(--muted,#758ba6);font-size:12px;text-decoration:none}.m-module-return .icon{width:14px;height:14px}</style>
