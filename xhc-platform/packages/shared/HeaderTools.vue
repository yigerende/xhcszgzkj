<script setup lang="ts">
import GlobalSearch from './GlobalSearch.vue'
import ThemeToggle from './ThemeToggle.vue'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import {canAdminPage} from './access'
import { useAuth } from './auth'
import { adminGroups, portalUrl } from './catalog'
import Icon from './Icon.vue'
import HeaderShortcuts from './HeaderShortcuts.vue'
import {useUnread} from './useUnread'
const props=defineProps<{admin?:boolean}>()
const {unread}=useUnread(!props.admin)
const auth=useAuth(),router=useRouter(),search=ref(false),query=ref(''),help=ref(false)
const entries=computed(()=>props.admin?adminGroups.flatMap(g=>g.items).filter(i=>canAdminPage(i.path,auth.can)):(auth.user?.menus||[]).filter(m=>m.path).map(m=>({path:m.path!,name:m.name,icon:m.icon})))
const shortcuts=computed(()=>(auth.user?.menus||[]).filter(m=>m.displayArea==='HEADER'&&m.path&&m.pageKey!=='messages'))
const matches=computed(()=>entries.value.filter(e=>e.name.includes(query.value.trim())))
function go(path:string){search.value=false;router.push(path)}
function keyboard(event:KeyboardEvent){if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();search.value=true}}

</script>
<template>
  <div class="ep-header-tools"><template v-if="admin"><span class="ep-environment">本地开发</span><a v-if="portalUrl" class="ep-view-portal" :href="portalUrl"><Icon name="monitor"/>员工门户<Icon name="arrowRight"/></a><button class="icon-button" aria-label="使用说明" @click="help=true"><Icon name="info"/></button></template><template v-else><slot name="before-search"/><GlobalSearch/><HeaderShortcuts :entries="shortcuts"/><button class="icon-button notification-button" v-if="auth.can('messages:read')" aria-label="消息通知" @click="router.push(auth.user?.menus.find(m=>m.pageKey==='messages')?.path||'/messages')"><Icon name="bell"/><span v-if="unread" class="unread-badge">{{unread>99?'99+':unread}}</span></button></template><ThemeToggle/><span class="ep-header-divider"/>
    <el-popover placement="bottom-end" :width="210" trigger="click"><template #reference><button class="ep-account" aria-label="账户菜单"><span class="ep-avatar">{{auth.user?.displayName[0]}}</span><b>{{auth.user?.displayName}}<small>{{admin?'系统管理员':'员工工作空间'}}</small></b><Icon name="chevronDown"/></button></template><div class="ep-account-menu"><p>{{auth.user?.username}} · 当前登录账号</p><button @click="help=true"><Icon name="info"/>使用说明</button><button @click="auth.logout"><Icon name="arrowRight"/>退出登录</button></div></el-popover>
  </div>
  <el-dialog v-model="search" title="搜索工作入口" width="min(560px,92vw)"><el-input v-model="query" placeholder="输入应用或功能名称" clearable/><button v-for="(item,i) in matches" :key="i" class="ep-search-result" @click="go(item.path)"><Icon :name="item.icon"/><span>{{item.name}}</span><Icon name="chevronRight"/></button><div v-if="!matches.length" class="ep-empty">没有匹配的入口</div></el-dialog>
  <el-dialog v-model="help" title="欢迎使用芯华超工作空间" width="min(520px,92vw)"><p style="line-height:2;color:#6b7e98">从流程中心发起申请、处理审批，并查看处理结果。管理后台可以查看组织权限、设计表单草稿。标有“待接入”或“配置预览”的功能尚未开放业务操作。</p></el-dialog>

</template>

<style scoped>.notification-button{position:relative}.unread-badge{position:absolute;right:-4px;top:-2px;background:#ca6a71;color:white;font-size:9px;border:2px solid white;min-width:18px;line-height:14px;padding:0 3px;border-radius:10px}</style>
