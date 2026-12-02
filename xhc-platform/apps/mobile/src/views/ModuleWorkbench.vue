<script setup lang="ts">
import {computed,defineAsyncComponent,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {useAuth,type MobileApplication} from '../../../../packages/shared/auth'
import PortalDashboard from '../../../../packages/shared/PortalDashboard.vue'
import Icon from '../../../../packages/shared/Icon.vue'
import {rememberDesk} from '../workbench'
import WorkbenchDock from '../components/WorkbenchDock.vue'
const MobileFlowDirectory=defineAsyncComponent(()=>import('../components/MobileFlowDirectory.vue'))
const DeskPersonalList=defineAsyncComponent(()=>import('../components/DeskPersonalList.vue'))
const DeskTodo=defineAsyncComponent(()=>import('../components/DeskTodo.vue'))
import MenuGrid from '../components/MenuGrid.vue'
const route=useRoute(),router=useRouter(),auth=useAuth(),functionsOpen=ref(false),search=ref('')
const deskTitle=ref('')
const view=computed(()=>['start','records','todo'].includes(String(route.query.view))?String(route.query.view):'home')
const dock=computed(()=>app.value?.mode==='WORKBENCH'&&!isLegacy.value&&app.value.availability!=='PREPARING')
function select(next:string){if(next==='functions'){search.value='';functionsOpen.value=true;return}if(app.value)void router.push({path:app.value.path,query:next==='home'?{}:{view:next}})}
const configured=computed(()=>String(route.params.id||'')),isLegacy=computed(()=>route.path.startsWith('/workspace/'))
const app=computed<MobileApplication|undefined>(()=>{
 if(!isLegacy.value)return auth.user?.applications?.find(item=>item.id===configured.value)
 const root=auth.user?.menus.find(menu=>menu.path===route.path)
 if(root)return {id:root.id,name:root.name,description:root.description,menuId:root.id,icon:root.icon,mode:'WORKBENCH',path:route.path,sortOrder:root.sortOrder}
})
watch(app,next=>{
 deskTitle.value=''
 if(!next||next.availability==='PREPARING')return
 if(next.mode==='DIRECT'&&next.targetPath){void router.replace(next.targetPath);return}
 if(auth.user&&next.mode==='WORKBENCH'&&!isLegacy.value)rememberDesk(auth.user,next)
},{immediate:true})
watch(()=>[app.value?.id,route.query.view],()=>{
 if(app.value&&route.query.view==='functions'){search.value='';functionsOpen.value=true;void router.replace({path:route.path})}
},{immediate:true})
</script>
<template>
 <div class="module-workbench" :class="{'with-dock':dock}">
  <header v-if="app&&view==='home'&&!deskTitle" class="module-heading">
   <div class="module-identity"><router-link to="/applications" class="module-back" aria-label="返回工作应用"><Icon name="chevronRight"/></router-link><h1>{{app.name}}</h1><button v-if="!dock&&app.availability!=='PREPARING'" class="module-functions-trigger" aria-label="打开本应用全部功能" @click="search='';functionsOpen=true"><Icon name="grid"/><span>全部功能</span></button></div>
  </header>
  <p v-if="!app" role="alert" class="module-error">当前应用不可访问</p>
  <section v-if="app?.availability==='PREPARING'" class="module-default"><h2>应用准备中</h2><p>{{app.availabilityNote||'当前尚未开放业务使用。'}}</p><router-link to="/applications">返回工作应用</router-link></section><MobileFlowDirectory v-else-if="app&&view==='start'&&auth.canPath('/requests/new')" :category-id="app.categoryId"/><DeskTodo v-else-if="app&&view==='todo'" :app="app"/><DeskPersonalList v-else-if="app&&view==='records'" :app="app"/><PortalDashboard v-else-if="app?.portalId" :key="app.portalId" mobile embedded :portal-id="app.portalId" @desk-title="deskTitle=$event" @functions="search='';functionsOpen=true"/>
  <section v-else-if="app" class="module-default"><h2>常用入口</h2><MenuGrid :root-id="app.menuId" :limit="4"/><button v-if="!dock" class="module-more" @click="functionsOpen=true">查看本应用全部功能 <Icon name="arrowRight"/></button></section>
  <WorkbenchDock v-if="dock&&app" :app="app" :view="view" :drawer="functionsOpen" @select="select"/><van-popup v-model:show="functionsOpen" position="right" class="module-drawer" safe-area-inset-bottom role="dialog" aria-label="本应用全部功能"><header><div><small>{{app?.name}}</small><h2>全部功能</h2></div><button aria-label="关闭全部功能" @click="functionsOpen=false"><Icon name="close"/></button></header><van-search v-model="search" placeholder="搜索本应用功能" shape="round"/><div class="module-drawer-body"><MenuGrid v-if="app" :root-id="app.menuId" :app-id="app.id" :search="search" @navigate="functionsOpen=false"/></div></van-popup>
 </div>
</template>
<style scoped>
.module-workbench{min-width:0}.module-workbench.with-dock{padding-bottom:calc(78px + env(safe-area-inset-bottom))}.with-dock :deep(.business-desk button[aria-label="打开本应用全部功能"]){display:none}.module-heading{padding:0 0 16px}.module-identity{display:flex;align-items:center;gap:8px;min-height:48px}.module-back{display:grid;place-items:center;width:32px;min-width:32px;height:44px;margin-left:-7px;color:var(--text,#263b57);text-decoration:none}.module-back .icon{width:20px;height:20px;transform:rotate(180deg)}.module-identity h1{min-width:0;margin:0;font-size:22px;font-weight:650;letter-spacing:-.5px;line-height:1.3;color:var(--text,#243750)}.module-functions-trigger{margin-left:auto;display:flex;align-items:center;gap:5px;border:0;border-radius:9px;background:var(--surface,#fff);color:var(--primary,#3777e8);padding:0 10px;font:inherit;font-size:11px;min-height:44px;white-space:nowrap;flex-shrink:0}.module-functions-trigger .icon{width:16px;height:16px}.module-heading>p{font-size:12px;color:var(--muted,#71839b);line-height:1.65;margin:4px 0 0}.module-heading :is(a,button):focus-visible{outline:2px solid var(--primary,#3777e8);outline-offset:2px;border-radius:8px}.module-default{padding-top:4px}.module-default>h2{font-size:15px;margin:0 0 14px}.module-drawer{box-sizing:border-box;width:100%;max-width:100vw;height:100dvh;min-height:0;overflow:hidden;background:var(--surface,#fff);display:flex;flex-direction:column;padding:env(safe-area-inset-top) 20px env(safe-area-inset-bottom)}.module-drawer>header{display:flex;align-items:center;justify-content:space-between;padding:24px 0 10px}.module-drawer>header small{font-size:12px;color:var(--muted,#8294ab)}.module-drawer>header h2{font-size:23px;margin:6px 0}.module-drawer>header button{width:44px;height:44px;border:1px solid var(--line,#e2e9f2);border-radius:13px;background:var(--surface,#fff);color:var(--text,#334867);font-size:25px}.module-drawer-body{min-height:0;min-width:0;width:100%;overflow-x:hidden;overflow-y:auto;overscroll-behavior:contain;flex:1;padding:12px 0 24px}.module-drawer>header{flex-shrink:0}.module-drawer>header button{display:grid;place-items:center;flex-shrink:0}.module-drawer>header button .icon{width:20px;height:20px}.module-drawer :deep(.van-search){flex-shrink:0;padding:8px 0 12px;background:transparent}.module-drawer :deep(.van-search__content){background:var(--surface,#fff);border:1px solid var(--line,#e4ebf5)}.module-drawer :deep(.van-field__control){color:var(--text,#263b57)}.module-error{padding:20px;color:#ac5050}.module-workbench :deep(.pd-mobile){padding:0!important}.module-workbench :deep(.pm-workspace){background:transparent!important}.module-workbench :deep(.pd-tools:empty){display:none}
</style>

<style scoped>.module-more{width:100%;min-height:44px;margin-top:12px;display:flex;justify-content:center;align-items:center;gap:8px;border:1px solid var(--line,#dce6f3);background:var(--surface,#fff);border-radius:12px;color:var(--primary,#3679ed)}</style>

<style>.m-main:has(>.module-workbench){padding-top:16px}</style>
