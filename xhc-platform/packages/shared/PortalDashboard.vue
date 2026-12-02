<script setup lang="ts">
import {ref,computed,onBeforeUnmount,watch,defineAsyncComponent} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import BusinessDeskControls from './BusinessDeskControls.vue'
import BusinessDeskHeader from './BusinessDeskHeader.vue'
import {activeDesktopLayout,desktopPageWidgets,desktopRegion,headlineMetrics} from './portal-desktop'
import {softPortalIcons} from './theme/portal-icon-style'
import PortalDesktopTopics from './PortalDesktopTopics.vue'
import PortalRecordCounts from './PortalRecordCounts.vue'
import PortalBoardSections from './PortalBoardSections.vue'
const PortalCompanyContent=defineAsyncComponent(()=>import('./PortalCompanyContent.vue'))
const PortalDirectory=defineAsyncComponent(()=>import('./PortalDirectory.vue'))
import type {PortalSubject} from './PortalSubjectNavigator.vue'
const PortalSubjectNavigator=defineAsyncComponent(()=>import('./PortalSubjectNavigator.vue'))
import {readPortalLayout,takePortalTransition} from './portal-navigation'
import {setWorkspaceCaption} from './workspace-page'
import {provide,shallowRef} from 'vue'
import {portalPreviewKey,type PortalPreview} from './portal-preview'
const PortalDataPreview=defineAsyncComponent(()=>import('./PortalDataPreview.vue'))
import PortalPeriodPicker from './PortalPeriodPicker.vue'
import {periodCaption,portalPeriod} from './portal-period'
import PortalMobileHeader from './PortalMobileHeader.vue'
import PortalMobileTools from './PortalMobileTools.vue'
import PortalWelcome from './PortalWelcome.vue'
import './portal-workplace.css'
import './portal-focus.css'
import './portal-overview.css'
import './portal-board.css'
import './business-desk.css'
import './mobile-business-desk.css'
import './portal-mobile-workbench.css'
import './portal-mobile-company.css'
import './portal-navigation.css'
import './portal-theme-suites.css'
import './portal-editorial.css'
import './portal-studio.css'
import './portal-campus.css'
import './portal-motion.css'
import {vPortalReveal} from './portal-reveal'
import './portal-mobile-workspace.css'
import PortalSuiteHeader from './PortalSuiteHeader.vue'
import {desktopPortalBackdrop,portalThemeStyle} from './portal-themes'
import {systemThemeSuite} from './system-theme'
import PortalEntryBar from './PortalEntryBar.vue'
import PortalSwitcher from './PortalSwitcher.vue'
const PortalIndicators=defineAsyncComponent(()=>import('./PortalIndicators.vue'))
const PortalMetricRecords=defineAsyncComponent(()=>import('./PortalMetricRecords.vue'))
const PortalAnalytics=defineAsyncComponent(()=>import('./PortalAnalytics.vue'))
import {analyticsTypes} from './portal-config'
import {api} from './api'
import {useAuth} from './auth'
import {useUnread} from './useUnread'
import PortalWidget from './PortalWidget.vue'
const PortalExtraWidget=defineAsyncComponent(()=>import('./PortalExtraWidget.vue'))
import {normalizePortal,widgetStyle} from './portal-config'
import Icon from './Icon.vue'
import {useContentMotion} from './useContentMotion'
import Logo from './Logo.vue'
const route=useRoute(),router=useRouter(),selectedPortal=ref(''),currentId=ref('')
const emit=defineEmits<{'desk-title':[title:string];functions:[]}>()
const preview=shallowRef<PortalPreview>()
provide(portalPreviewKey,data=>{preview.value=data})
const requestedPortal=computed(()=>String(props.portalId||route.params.portalId||route.query.portal||''))
const props=defineProps<{mobile?:boolean;portalId?:string;embedded?:boolean;sidebarNavigation?:boolean;initialLayout?:{id:string;configuration:any}}>(),auth=useAuth(),{unread}=useUnread(),config=shallowRef<any>(),error=ref(''),workTotal=ref<number>(),calendarTotal=ref<number>(),busy=ref(true),activePage=ref('main')
watch(()=>[route.fullPath,auth.user?.username],()=>{preview.value=undefined},{flush:'post'})
const period=ref('year'),from=ref(''),to=ref(''),customFrom=ref(''),customTo=ref(''),periodError=ref('')
function selectPeriod(value:string,start:string,end:string){period.value=value;from.value=start;to.value=end;customFrom.value=start;customTo.value=end;periodError.value=''}
function setPeriod(value:string){const range=portalPeriod(value);selectPeriod(value,range.from,range.to)}
const reportLabel=computed(()=>periodCaption(period.value,from.value,to.value)+({week:'经营周报',quarter:'经营季报',year:'经营年报'}[period.value]||'经营月报'))
function applyPeriod(){const days=(Date.parse(customTo.value)-Date.parse(customFrom.value))/86400000;if(!Number.isFinite(days)||days<0||days>366){periodError.value='请选择有效且不超过 367 天的期间';return}period.value='custom';periodError.value='';from.value=customFrom.value;to.value=customTo.value}
setPeriod('year')
const suite=systemThemeSuite
const grid=ref<HTMLElement>()
useContentMotion(grid,()=>[currentId.value,activePage.value,busy.value],()=>config.value?.motionStyle==='subtle')
const periodExpanded=ref(false)
const mobileWorkspace=computed(()=>props.mobile&&config.value?.mobileLayout==='workspace')
const mobileWorkbench=computed(()=>props.mobile&&['workbench','company','workspace'].includes(config.value?.mobileLayout))
const sidebarIdentifiesPortal=computed(()=>{
 const nav=config.value?.navigation
 return props.sidebarNavigation&&nav?.placement==='sidebar'&&nav.standalone
})
const desktopLayout=computed(()=>activeDesktopLayout(config.value,props.mobile))
const softIcons=computed(()=>!!desktopLayout.value&&config.value?.desktopIconStyle==='softSolid')
provide(softPortalIcons,softIcons)
const campusStyle=computed(()=>['campus','fieldReport'].includes(config.value?.contentStyle))
const campus=computed(()=>!props.mobile&&!desktopLayout.value&&campusStyle.value)
const fieldReport=computed(()=>campus.value&&config.value?.contentStyle==='fieldReport')
const studio=computed(()=>!desktopLayout.value&&(config.value?.contentStyle==='studio'||(props.mobile&&campusStyle.value)))
const editorial=computed(()=>studio.value||!desktopLayout.value&&config.value?.contentStyle==='editorial')
const desk=computed(()=>config.value?.contentStyle==='desk')
const overview=computed(()=>!!desktopLayout.value||desk.value||config.value?.contentStyle==='overview')
const crmDefinitions=ref<any[]>([])
watch(()=>overview.value&&config.value?.widgets?.some((w:any)=>w.type==='crmRecords'),async(needed,_,invalidate)=>{
 crmDefinitions.value=[]
 if(!needed)return
 const request=new AbortController()
 invalidate(()=>request.abort())
 try{const data=await api<any[]>('/crm/catalog',{signal:request.signal});if(!request.signal.aborted)crmDefinitions.value=data}catch{/* Standard title and status remain available. */}
},{immediate:true})
const headlineOffsets=computed(()=>{
 const offsets:Record<string,number>={}
 let count=0
 for(const w of widgets.value)if(w.type==='kpi'){
  offsets[w.id]=count
  count+=headlineMetrics(w.analysis?.metrics||[],w,!!desktopLayout.value).length
 }
 return offsets
})
const headlineReadings=ref<Record<string,Record<string,any>>>({})
const panoramaReadings=computed(()=>Object.assign({},...Object.values(headlineReadings.value)))
const trendByWidget=ref<Record<string,Record<string,string>>>({})
const deskSparks=computed(()=>Object.assign({},...Object.values(trendByWidget.value)))
const recordCounts=ref<Record<string,number|undefined>>({})
const countWidgets=computed(()=>(desktopLayout.value==='hub'||overview.value&&!widgets.value.some((w:any)=>w.type==='kpi'))
 ? widgets.value.filter((w:any)=>['records','crmRecords'].includes(w.type)&&(desktopLayout.value?desktopRegion(w):w.appearance?.overviewRegion)!=='more'&&!(w.appearance?.emptyState==='hide'&&recordCounts.value[w.id]===0)).slice(0,desktopLayout.value==='hub'?4:6) : [])
function previewCount(w:any){
 const menus=auth.user?.menus||[]
 const keys=w.type==='crmRecords'?['crm-'+w.sourceId]:['model-view:'+w.sourceId+':'+w.recordView,'model:'+w.sourceId]
 const destination=keys.map(key=>menus.find(m=>m.pageKey===key)?.path).find(Boolean)
 preview.value={title:w.title,section:'记录数量',fields:[{label:'当前范围',value:String(recordCounts.value[w.id]??'—')+' 条'}],
  action:destination?'进入业务页面':'查看门户明细',open:()=>destination?router.push(destination):focusWidget(w.id)}
}
function focusWidget(id:string){
 const target=Array.from(grid.value?.querySelectorAll<HTMLElement>('[data-widget]')||[]).find(el=>el.dataset.widget===id)
 target?.scrollIntoView({block:'center'});target?.querySelector<HTMLElement>('a,button')?.focus({preventScroll:true})
}
const executive=computed(()=>config.value?.dashboard?.enabled===true)
const selectedSubject=ref<PortalSubject>({organization:'',person:'',position:'',name:'全公司'})
const subjectEnabled=computed(()=>config.value?.pages?.find((p:any)=>p.id===activePage.value)?.scopeEnabled===true&&auth.can('directory:read'))
const effectiveSubject=computed(()=>subjectEnabled.value?selectedSubject.value:{organization:'',person:'',position:'',name:'全公司'})
const workplace=computed(()=>config.value?.layoutStyle==='workplace')
const date=new Date(),hour=Number(new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',hour:'numeric',hourCycle:'h23'}).formatToParts(date).find(p=>p.type==='hour')?.value||'12'),greeting=hour<12?'上午好':hour<18?'下午好':'晚上好',dateLabel=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'long'}).format(date)
const apps=computed(()=>{const ids=new Set<string>((config.value?.widgets||[]).filter((w:any)=>['apps','links'].includes(w.type)).flatMap((w:any)=>w.menuIds||[]));return (auth.user?.menus||[]).filter(m=>m.path&&m.path!=='/'&&(!workplace.value||ids.has(m.id))).length})
const available=(t:string,w:any={})=>t==='directory'&&auth.can('directory:read')||[...analyticsTypes,'text','links','indicators','carousel','timeline'].includes(t)||t==='records'&&auth.can('records:read')&&auth.can('model:'+w.sourceId+':read')||t==='crmRecords'&&auth.can('crm:'+w.sourceId+':read')||t==='metrics'||t==='apps'||t==='work'&&['workflow:tasks','workflow:read','workflow:handled'].some(auth.can)||t==='crm'&&(auth.can('crm:overview:read')||auth.can('crm:analytics:read'))||t==='assistant'&&auth.canPath('/assistant')||['notices','calendar','messages'].includes(t)&&auth.can(t+':read')
const widgets=computed(()=>{const allowed=(config.value?.widgets||[]).filter((w:any)=>available(w.type,w));if(desktopLayout.value)return desktopPageWidgets(allowed,activePage.value,desktopLayout.value!=='panorama');const w=allowed.filter((w:any)=>(props.mobile?w.mobileVisible:w.desktopVisible!==false)&&w.pageId===activePage.value);return props.mobile?[...w].sort((a,b)=>a.mobileOrder-b.mobileOrder):w})
const desktopCompanions=computed(()=>desktopLayout.value?(config.value?.widgets||[]).filter((w:any)=>['records','crmRecords'].includes(w.type)&&w.desktopVisible!==false&&available(w.type,w)&&config.value.pages.some((p:any)=>p.id===w.pageId)):[])
const phoneHeadline=computed(()=>widgets.value.find((w:any)=>w.type==='kpi'&&w.appearance?.overviewRegion==='headline')?.id)
watch([currentId,activePage,from,to,effectiveSubject,busy],()=>{trendByWidget.value={};headlineReadings.value={}},{flush:'sync'})
watch([currentId,activePage,effectiveSubject,busy],()=>{recordCounts.value={}}, {flush:'sync'})
const hasSharedContent=computed(()=>!!(effectiveSubject.value.person||effectiveSubject.value.organization||effectiveSubject.value.position)&&widgets.value.some((w:any)=>![...analyticsTypes,'records','crmRecords'].includes(w.type)))
const metrics=computed(()=>[{name:'待处理审批',value:workTotal.value??'—',unit:'项',note:'当前可办理事项',icon:'flow'},{name:'未读消息',value:auth.can('messages:read')?unread.value:'—',unit:'条',note:'及时掌握工作动态',icon:'bell'},{name:workplace.value?'常用服务':'可用入口',value:apps.value,unit:'个',note:workplace.value?'常用业务，一步直达':'按当前账号授权',icon:'grid'},{name:'近期日程',value:calendarTotal.value??'—',unit:'项',note:'未来一周的工作安排',icon:'calendar'}])
let firstLayout=props.initialLayout
let controller:AbortController|undefined,sequence=0
async function load(){
 const n=++sequence,requested=requestedPortal.value
 controller?.abort();controller=new AbortController()
 busy.value=true;error.value='';workTotal.value=undefined;calendarTotal.value=undefined
 // Keep the published header mounted while loading; business widgets wait for fresh authorization.
 try{
  const entry=takePortalTransition(route.meta,auth.user?.username,requested)
  if(entry?.error)throw entry.error
  const initial=firstLayout;firstLayout=undefined
  const r=entry?.layout??(initial&&initial.id===requested?initial:await readPortalLayout(requested,controller.signal))
  if(n!==sequence)return
  const next=normalizePortal(r.configuration),changed=currentId.value!==r.id
  currentId.value=r.id;selectedPortal.value=requested;config.value=next
  if(props.embedded)emit('desk-title',next.contentStyle==='desk'?next.banner?.title||next.name:'')
  if(!props.embedded&&requested&&(route.query.portal===r.id||route.params.portalId===r.id))setWorkspaceCaption(auth.user?.username,route,next.contentStyle==='desk'?(next.banner?.title||next.name):next.name)
  if(changed){setPeriod(activeDesktopLayout(next,props.mobile)==='panorama'?'month':next.dashboard.defaultPeriod);selectedSubject.value={organization:'',person:'',position:'',name:'全公司'}}
  if(!next.pages.some((p:any)=>p.id===activePage.value))activePage.value=next.pages[0]?.id||''
 }catch(e){
  if(n===sequence){config.value=undefined;currentId.value='';if(props.embedded)emit('desk-title','');error.value=(e as Error).message}
 }finally{if(n===sequence)busy.value=false}
}
watch(activePage,()=>{workTotal.value=undefined;calendarTotal.value=undefined})
function switchPortal(){router.replace({...(route.params.portalId?{path:'/'}:{}),query:{...route.query,portal:selectedPortal.value||undefined}})}
watch(requestedPortal,()=>{activePage.value='main';periodExpanded.value=false;void load()})
void load()
onBeforeUnmount(()=>{sequence++;controller?.abort()})
</script>
<template><PortalDataPreview v-if="preview" :data="preview" :motion="config?.motionStyle" @close="preview=undefined"/><PortalMetricRecords v-if="route.query.metricWidget&&currentId" :portal-id="currentId" :mobile="mobile"/><div :data-desktop-icons="desktopLayout&&config?.desktopIconStyle" :data-desktop-backdrop="desktopPortalBackdrop(config,mobile)" :data-desktop-layout="desktopLayout" :data-portal-motion="config?.motionStyle" :data-portal-suite="suite" :data-desk-featured="desk&&config?.banner?.visible&&config?.banner?.decoration==='circuit'||undefined" :aria-busy="busy" :class="[mobile?'pd-mobile':['ep-portal-page','ep-theme-'+(config?.theme||'blue')],{'pd-executive':executive,'pd-workplace':workplace&&!editorial,'pd-focus':config?.contentStyle==='focus','pd-overview':overview,'business-desk':desk&&!desktopLayout,'pd-editorial':editorial,'pd-campus':campus,'pd-field-report':fieldReport,'pd-studio':studio,'pm-workbench':mobileWorkbench&&!editorial,'pm-workspace':mobileWorkspace,'pm-company':mobile&&!editorial&&config?.mobileLayout==='company'}]" :style="{maxWidth:!mobile&&config?.maxWidth?config.maxWidth+'px':undefined,margin:'auto',padding:mobile&&studio?'min('+config.padding+'px, 1vw)':config?.padding+'px','--portal-inset':config?.padding+'px',...(desktopLayout?{}:portalThemeStyle(config,suite))}"><BusinessDeskHeader v-if="!desktopLayout&&desk&&config&&!sidebarIdentifiesPortal" :config="config" :mobile="mobile"><BusinessDeskControls v-if="!mobile||!phoneHeadline" :config="config" :mobile="mobile" :embedded="embedded" :period="period" :page="activePage" :from="from" :to="to" :error="periodError" @functions="emit('functions')" @refresh="load" @page="activePage=$event" @period="setPeriod" @dates="(a,b)=>{customFrom=a;customTo=b;applyPeriod()}"/></BusinessDeskHeader><template v-else-if="!desktopLayout&&!embedded&&!sidebarIdentifiesPortal"><header v-if="editorial" class="journal-mast"><h1>{{config.name}}</h1><PortalSwitcher v-if="!portalId&&!route.params.portalId" v-model="selectedPortal" compact :name="config.name" :disabled="busy" @change="switchPortal"/><time>{{dateLabel}}</time></header><header v-else-if="overview" class="po-heading"><div v-if="desk" class="desk-title"><h1>{{config.banner?.title||config.name}}</h1><p v-if="config.banner?.subtitle">{{config.banner.subtitle}}</p></div><h1 v-else>{{config.name}}</h1><span>{{dateLabel}}</span><PortalSwitcher v-if="!portalId&&!route.params.portalId&&(mobile||config.navigation?.placement!=='sidebar')" v-model="selectedPortal" compact :disabled="busy" @change="switchPortal"/><button type="button" aria-label="刷新门户数据" title="刷新数据" :disabled="busy" @click="load"><Icon name="refresh"/></button></header><PortalSuiteHeader v-else-if="suite!=='current'&&config" :name="config.name" :person="auth.user?.displayName" :greeting="greeting" :date="dateLabel" :banner="config.banner" :mobile="mobile" :busy="busy" @refresh="load"><PortalSwitcher v-if="!portalId&&!route.params.portalId&&(mobile||config?.navigation?.placement!=='sidebar')" v-model="selectedPortal" :name="config.name" :disabled="busy" :compact="mobile" @change="switchPortal"/></PortalSuiteHeader><PortalMobileHeader v-else-if="mobileWorkbench&&config" :name="config.name" :person="auth.user?.displayName" :greeting="greeting" :date="dateLabel" :show-greeting="config.banner.showGreeting" :busy="busy" @refresh="load"><PortalSwitcher v-model="selectedPortal" :name="config.name" :disabled="busy" compact @change="switchPortal"/></PortalMobileHeader><PortalWelcome v-else-if="workplace&&config" :name="config.name" :person="auth.user?.displayName" :greeting="greeting" :date="dateLabel" :banner="config.banner" :busy="busy" @refresh="load"><PortalSwitcher v-if="!portalId&&!route.params.portalId&&(mobile||config?.navigation?.placement!=='sidebar')" v-model="selectedPortal" :name="config.name" :compact="mobile" :disabled="busy" @change="switchPortal"/></PortalWelcome><template v-else-if="config"><section v-if="executive" class="ed-heading"><div><h1>{{config.banner.title}}</h1><p v-if="config.banner.subtitle">{{config.banner.subtitle}}</p></div><div class="ed-heading-right"><span><i/>{{dateLabel}}</span><button @click="load" :disabled="busy"><Icon name="refresh"/>刷新数据</button></div></section><template v-else-if="mobile"><div class="m-greeting"><p>{{dateLabel}}</p><h1>{{greeting}}，{{auth.user?.displayName}}</h1><span>{{config?.name||'我的工作空间'}}</span></div><section v-if="config?.banner.visible!==false" class="m-hero"><h2>{{config?.banner.title||'欢迎回到工作空间'}}</h2><p v-if="config?.banner.subtitle">{{config?.banner.subtitle}}</p><Icon name="flow"/></section></template><template v-else><div class="ep-context"><div><Icon name="building"/><span>芯华超科技</span><i>/</i><b>我的工作空间</b><span class="ep-context-tag">{{config?.name||'员工门户'}}</span></div><button class="pd-refresh" :disabled="busy" @click="load">刷新门户</button></div><section v-if="config?.banner.visible!==false" class="ep-welcome-banner"><div><h1><template v-if="config?.banner.showGreeting!==false">{{greeting}}，{{auth.user?.displayName}}<span>，{{config?.banner.title||'欢迎回到工作空间'}}</span></template><template v-else>{{config?.banner.title}}</template></h1><p v-if="config?.banner.subtitle">{{config?.banner.subtitle}}</p><div class="ep-welcome-bottom"><span><Icon name="calendar"/>{{dateLabel}}</span></div></div><div class="ep-banner-art" aria-hidden="true"><div class="ep-orbit orbit-one"/><div class="ep-orbit orbit-two"/><div class="ep-orbit orbit-three"/><div class="ep-chip"><Logo monochrome/><span>XHC</span></div><i class="ep-star star-one"/><i class="ep-star star-two"/><i class="ep-star star-three"/></div></section></template><PortalSwitcher v-if="!portalId&&!route.params.portalId&&(mobile||config?.navigation?.placement!=='sidebar')" v-model="selectedPortal" :name="config?.name" :disabled="busy" @change="switchPortal"/></template><PortalEntryBar v-if="config?.navigation?.showEntries&&!mobileWorkbench&&(mobile||config?.navigation?.placement!=='sidebar')" :current-id="currentId" :disabled="busy" @choose="selectedPortal=$event;switchPortal()"/><PortalSwitcher v-if="mobile&&!config&&!busy" v-model="selectedPortal" :disabled="busy" @change="switchPortal"/></template><p v-if="error" role="alert" class="pd-error">{{error}} <button @click="load">重试</button></p><div v-if="busy&&!config&&!sidebarNavigation" class="pd-header-placeholder" aria-hidden="true"><div class="pd-placeholder-title"/><div class="pd-placeholder-banner"/></div><div v-if="busy" class="pd-loading" role="status">正在加载工作空间…</div><template v-if="config&&!busy"><PortalEntryBar v-if="desktopLayout&&!embedded&&config.navigation?.showEntries&&config.navigation?.placement!=='sidebar'" :current-id="currentId" :disabled="busy" @choose="selectedPortal=$event;switchPortal()"/><PortalMobileTools v-if="!desk&&mobileWorkbench&&!editorial" :pages="config.pages" v-model="activePage" :show-period="executive" :period="period" v-model:expanded="periodExpanded"><div v-if="executive" class="ed-controls"><div class="ed-period"><button v-for="p in [{id:'week',title:'本周'},{id:'month',title:'本月'},{id:'quarter',title:'本季'},{id:'year',title:'本年'}]" :key="p.id" :class="{active:period===p.id}" @click="setPeriod(p.id)">{{p.title}}</button></div><div class="ed-dates"><input type="date" v-model="customFrom" aria-label="统计开始日期"><span>至</span><input type="date" v-model="customTo" aria-label="统计结束日期"><button @click="applyPeriod">应用</button></div><span class="ed-scope"><Icon name="shield"/>当前授权数据 · 快照按指标口径取数</span></div><p v-if="periodError" class="pd-error">{{periodError}}</p></PortalMobileTools><div v-else-if="!desktopLayout&&(!desk||sidebarIdentifiesPortal)" class="pd-tools"><div v-if="executive" class="ed-controls"><div class="ed-period"><button v-for="p in [{id:'week',title:'本周'},{id:'month',title:'本月'},{id:'quarter',title:'本季'},{id:'year',title:'本年'}]" :key="p.id" :class="{active:period===p.id}" @click="setPeriod(p.id)">{{p.title}}</button></div><details class="pd-date-popover"><summary><Icon name="calendar"/>{{period==='custom'?'已选日期':'自选'}}</summary><div class="ed-dates"><input type="date" v-model="customFrom" aria-label="统计开始日期"><span>至</span><input type="date" v-model="customTo" aria-label="统计结束日期"><button @click="applyPeriod">应用</button></div></details></div><p v-if="periodError" class="pd-error">{{periodError}}</p><label v-if="overview&&config.pages.length>1" class="po-view">专题视图<select v-model="activePage"><option v-for="p in config.pages" :key="p.id" :value="p.id">{{p.title}}</option></select></label><nav v-else-if="config?.pages.length>1" class="pd-pages" aria-label="门户页签"><button v-for="p in config.pages" :key="p.id" :aria-current="activePage===p.id?'page':undefined" :class="{active:activePage===p.id}" @click="activePage=p.id">{{p.title}}</button></nav></div><PortalSubjectNavigator v-if="subjectEnabled && desktopLayout!=='panorama'" :shared-content="hasSharedContent" :portal-id="currentId" :page-id="activePage" :mobile="mobile" v-model="selectedSubject"/><p v-if="!config.pages.length" class="pd-loading">当前岗位暂无已授权的门户内容，请联系管理员配置。</p><PortalRecordCounts v-if="!desktopLayout" :widgets="countWidgets" :counts="recordCounts" :dynamic="config.motionStyle==='dynamic'" @preview="previewCount"/><div ref="grid" v-portal-reveal="config.motionStyle" class="pd-grid" :class="{'po-board-grid':overview}" :style="{gridTemplateColumns:mobile?'1fr':'repeat('+(config?.columns||12)+',minmax(0,1fr))',gap:config?.gap+'px'}"><PortalBoardSections :soft-icons="softIcons" :columns="config.columns" :key="currentId" :companions="desktopCompanions" :widgets="widgets" :enabled="overview" :desktop-layout="desktopLayout" :period-label="desktopLayout==='panorama'?reportLabel:from.slice(0,7)===to.slice(0,7)?from.slice(0,7).replace('-',' 年 ')+' 月':from+' 至 '+to" :banner="config.banner" :title="desktopLayout==='panorama'?(activePage===config.pages[0]?.id?'公司经营总览':config.pages.find((p:any)=>p.id===activePage)?.title):config.banner?.title||config.name" :desk="desk" :mobile="mobile">
<template #subject><PortalSubjectNavigator v-if="subjectEnabled && desktopLayout==='panorama'" :portal-id="currentId" :page-id="activePage" v-model="selectedSubject" :shared-content="hasSharedContent"/></template>
<template #controls><PortalDesktopTopics v-if="desktopLayout==='panorama'" :pages="config.pages" :active="activePage" @select="activePage=$event"/><PortalSwitcher v-if="!portalId&&!route.params.portalId&&config.navigation?.placement!=='sidebar'" v-model="selectedPortal" :name="config.name" compact :disabled="busy" @change="switchPortal"/><span v-if="desktopLayout==='panorama'" class="pc-scope">{{effectiveSubject.name}}</span><PortalPeriodPicker v-if="desktopLayout==='panorama'" :period="period" :from="from" :to="to" @select="selectPeriod" @refresh="load"/><BusinessDeskControls v-else external-pages :config="config" :period="period" :page="activePage" :from="from" :to="to" :error="periodError" @refresh="load" @page="activePage=$event" @period="setPeriod" @dates="(a,b)=>{customFrom=a;customTo=b;applyPeriod()}"/></template>
<template #counts><PortalRecordCounts :widgets="countWidgets" :counts="recordCounts" :dynamic="config.motionStyle==='dynamic'" @preview="previewCount"/></template>
<template #headline="{w}"><div class="phone-overview-title"><h2>{{w.title}}</h2><BusinessDeskControls v-if="w.id===phoneHeadline" :config="config" :mobile="mobile" :embedded="embedded" :period="period" :page="activePage" :from="from" :to="to" :error="periodError" @functions="emit('functions')" @refresh="load" @page="activePage=$event" @period="setPeriod" @dates="(a,b)=>{customFrom=a;customTo=b;applyPeriod()}"/></div></template><template #default="{w,region}"><div v-if="w.type==='metrics'" class="pd-metrics" :data-widget="w.id" :data-emphasis="w.appearance?.emphasis" :data-density="w.appearance?.density" :style="widgetStyle(w,mobile)"><div v-for="m in metrics" :key="m.name"><span>{{m.name}}<Icon :name="m.icon"/></span><strong>{{m.value}}<small>{{m.unit}}</small></strong><p>{{m.note}}</p></div></div><PortalCompanyContent :campus="campus" :field-report="fieldReport" :class="{'industry-cover':campus && !fieldReport && w.type==='carousel' && w.span===config.columns}" :dynamic="config.motionStyle==='dynamic'" v-else-if="['carousel','timeline'].includes(w.type)" :widget="w" :mobile="mobile" :editorial="!editorial&&config.mobileLayout==='company'" :style="widgetStyle(w,mobile)"/><PortalAnalytics :marketing="desktopLayout==='marketing'" :period="period" :panorama="desktopLayout==='panorama'" :readings="panoramaReadings" @headline-values="(id,values)=>headlineReadings[id]=values" :desktop="!!desktopLayout" :desk="desk||!!desktopLayout||campus&&w.type==='kpi'" :desk-sparks="deskSparks" @desk-trend="(id,lines)=>trendByWidget[id]=lines" :dynamic="config.motionStyle==='dynamic'" :headline="region==='headline'" :headline-offset="headlineOffsets[w.id]" :overview="overview" :compact="mobileWorkspace||overview||editorial" v-else-if="analyticsTypes.includes(w.type)" :widget="w" :portal-id="currentId" :from="from" :to="to" :subject="effectiveSubject" :mobile="mobile" :style="widgetStyle(w,mobile)"/><PortalDirectory v-else-if="w.type==='directory'" :portal-id="currentId" :widget="w" :mobile="mobile" :style="widgetStyle(w,mobile)"/><PortalIndicators v-else-if="w.type==='indicators'" :widget="w" :mobile="mobile" :style="widgetStyle(w,mobile)"/><PortalExtraWidget :desktop="!!desktopLayout" :pc-companion="region==='companion'" :month="from.slice(0,7)" :desk="desk" :editorial="editorial" :crm-definitions="crmDefinitions" :overview="overview" :compact="mobileWorkspace||overview||editorial" @record-count="recordCounts[w.id]=$event" :portal-id="currentId" :subject="effectiveSubject" v-else-if="['records','crmRecords','text','links'].includes(w.type)" :widget="w" :mobile="mobile" :style="widgetStyle(w,mobile)"/><PortalWidget v-else :field-report="fieldReport" :desk="desk" :studio="studio" :editorial="editorial||campus&&w.type==='notices'" :compact="mobileWorkspace||overview||editorial||campus" :widget="w" :mobile="mobile" :style="widgetStyle(w,mobile)" @work-total="workTotal=$event" @calendar-total="calendarTotal=$event"/></template></PortalBoardSections></div></template></div></template>
<style scoped>
.pd-header-placeholder{margin-bottom:20px}.pd-placeholder-title{height:63px;width:240px;margin-bottom:22px;border-radius:8px;background:#e9eef5}.pd-placeholder-banner{height:169px;border-radius:14px;background:#e9eef5}.pd-loading{min-height:240px;display:flex;align-items:center;justify-content:center;color:#8797ad;font-size:13px}

.pd-executive{position:relative}.pd-executive:not(.pd-mobile) .pd-switcher{position:absolute;right:0;top:71px;margin:0}.pd-executive:not(.pd-mobile) .pd-switcher>span{display:none}.pd-executive:not(.pd-mobile) .ed-heading{padding-top:0;padding-bottom:28px;min-height:104px}.pd-executive:not(.pd-mobile) .ed-heading h1{margin:7px 0}.pd-executive .ed-controls{padding:8px 12px}.pd-executive .ed-dates input{padding:5px 8px}.pd-executive .ed-period button{padding:6px 17px}

.ed-heading{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:16px 0 24px}.ed-eyebrow{font-size:10px;letter-spacing:2px;color:#8398b8;font-weight:600}.ed-heading h1{font-size:26px;font-weight:650;letter-spacing:.5px;margin:10px 0 9px;color:#243c60}.ed-heading p{font-size:12px;color:#8b9bb1;margin:0}.ed-heading-right{display:flex;gap:18px;align-items:center;color:#869ab7;font-size:11px}.ed-heading-right>span{display:flex;align-items:center;gap:7px}.ed-heading-right i{width:6px;height:6px;border-radius:50%;background:#6da992}.ed-heading-right button{border:1px solid #dce5f0;border-radius:6px;background:#fff;color:#607b9e;font:inherit;padding:9px 12px;display:flex;align-items:center;gap:7px;cursor:pointer}.ed-heading-right svg{width:13px;height:13px}.ed-controls{display:flex;align-items:center;gap:14px;background:#fff;border:1px solid #e3e9f3;border-radius:8px;padding:10px 14px;margin:0 0 10px;flex-wrap:wrap}.ed-period{display:flex;border:1px solid #e4eaf4;border-radius:5px;overflow:hidden}.ed-period button{border:0;border-right:1px solid #e4eaf4;color:#7d90ab;background:#fff;font:inherit;font-size:11px;padding:7px 17px;cursor:pointer}.ed-period button:last-child{border:0}.ed-period button.active{background:#edf3ff;color:#3f6bcb}.ed-dates{display:flex;align-items:center;gap:9px;font-size:10px;color:#9aacc3}.ed-dates input{border:1px solid #e3eaf4;border-radius:5px;padding:6px 8px;color:#6a80a1;font:inherit;background:#fff}.ed-dates button{border:0;background:#f2f5fb;color:#6b82a6;font:inherit;padding:7px 11px;border-radius:4px;cursor:pointer}.ed-scope{margin-left:auto;display:flex;align-items:center;gap:5px;font-size:9px;color:#9aa9bd}.ed-scope svg{width:12px;height:12px}.pd-mobile .ed-heading{padding:4px 2px 20px;align-items:start}.pd-mobile .ed-heading h1{font-size:23px}.pd-mobile .ed-heading p{font-size:10px;line-height:1.8}.pd-mobile .ed-heading-right>span{display:none}.pd-mobile .ed-heading-right button{white-space:nowrap;font-size:10px;padding:8px}.pd-mobile .ed-heading-right svg{display:none}.pd-mobile .ed-heading-right{padding-top:26px}.pd-mobile .ed-eyebrow{font-size:8px}.pd-mobile .ed-controls{gap:10px;padding:12px}.pd-mobile .ed-scope{margin-left:0}.pd-mobile .ed-dates{width:100%;gap:6px}.pd-mobile .ed-dates input{min-width:0;flex:1;width:115px}.pd-mobile .ed-period{width:100%}.pd-mobile .ed-period button{flex:1}
.pd-switcher{display:flex;align-items:center;flex-wrap:wrap;gap:12px;margin:4px 0 16px;font-size:12px;color:#7f94ae}.pd-switcher label{display:flex;align-items:center;gap:10px}.pd-switcher select{padding:8px 32px 8px 12px;border:1px solid #dbe4f1;border-radius:7px;color:#4a668a;background:#fff;font:inherit;max-width:260px}.pd-switcher>span{font-size:10px;color:#99a9bf}.pd-switcher button{border:0;background:transparent;color:#577ab6;font:inherit}.pd-mobile .pd-switcher{gap:8px}.pd-mobile .pd-switcher>span{display:none}.pd-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:22px}.pd-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(120px,100%),1fr));gap:18px;min-width:0}.pd-metrics>div{padding:21px 24px;background:#fff;border:1px solid #e3eaf4;border-radius:9px;min-width:0}.pd-metrics>div>span{display:flex;align-items:center;justify-content:space-between;font-size:12px;color:#8b9db5;gap:10px}.pd-metrics svg{width:17px;height:17px;color:#95acd1}.pd-metrics strong{display:block;font-size:30px;color:#405f89;margin:16px 0 9px;font-weight:600}.pd-metrics strong small{font-size:11px;font-weight:400;color:#9aabc2;margin-left:8px}.pd-metrics p{font-size:10px;color:#a2b0c5;margin:0;line-height:1.7}.pd-refresh{font-size:11px;color:#8197b6;background:none;border:0;cursor:pointer}.pd-loading{padding:50px;color:#8e9fb8;background:#fff;border-radius:10px;text-align:center}.pd-error{padding:15px;color:#b56b71;background:#fff1f1;border-radius:7px}.pd-mobile .pd-grid{grid-template-columns:1fr;gap:16px}.pd-mobile .pd-metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.pd-mobile .pd-metrics>div{padding:17px}.pd-mobile .pd-metrics strong{font-size:26px;margin:12px 0 8px}@media(max-width:1100px){.pd-metrics{gap:12px}.pd-metrics>div{padding:16px}.pd-grid{gap:16px}}</style>

<style scoped>.pd-scope-shared{font-size:11px;line-height:1.7;color:#7f90a7;margin:-8px 0 18px;padding:0 3px}</style>
