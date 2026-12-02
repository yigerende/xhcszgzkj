import metricCatalog from '../../server/src/main/resources/portal/metric-catalog.json'
export const executiveMetrics:any[]=metricCatalog
export const analyticsTypes=['kpi','trend','ranking','composition','targets','risks']
export function defaultAnalysis(){return {metrics:[JSON.parse(JSON.stringify(executiveMetrics[0]))],dimension:'@status',chart:'line',accent:'#3563e9'}}
export const portalLibrary=[{type:'carousel',title:'品牌轮播',icon:'image',span:12},{type:'timeline',title:'发展历程',icon:'flag',span:12},{type:'directory',title:'组织通讯录',icon:'addressBook',span:12},{type:'kpi',title:'核心指标卡',icon:'chart',span:12},{type:'trend',title:'经营趋势图',icon:'chart',span:8},{type:'ranking',title:'分类排行',icon:'chart',span:8},{type:'composition',title:'构成分析',icon:'chart',span:4},{type:'targets',title:'目标达成',icon:'flag',span:4},{type:'risks',title:'指标预警',icon:'bell',span:4},{type:'indicators',title:'经营指标',icon:'chart',span:12},{type:'metrics',title:'工作概览',icon:'chart',span:12},{type:'work',title:'我的工作',icon:'flow',span:8},{type:'apps',title:'常用应用',icon:'grid',span:4},{type:'notices',title:'公告资讯',icon:'file',span:8},{type:'calendar',title:'我的日程',icon:'calendar',span:4},{type:'messages',title:'最新消息',icon:'bell',span:4},{type:'crm',title:'销售概览',icon:'briefcase',span:8},{type:'assistant',title:'业务助手',icon:'sparkles',span:4},{type:'records',title:'业务台账',icon:'table',span:8},{type:'crmRecords',title:'CRM 业务列表',icon:'briefcase',span:8},{type:'text',title:'图文内容',icon:'file',span:12},{type:'links',title:'快捷链接',icon:'grid',span:4}]
export function normalizePortal(c:any){
 c.motionStyle??='dynamic';
 c.mobileLayout??='standard';c.contentStyle??='standard';c.navigation??={showEntries:false,featured:false,sortOrder:100,icon:'monitor',description:''};c.navigation.placement??='inline';c.layoutStyle??='classic';c.dashboard??={enabled:false,defaultPeriod:'year'};c.autoAssign??=true;c.columns??=12;c.gap??=22;c.padding??=0;c.maxWidth??=0;c.background??='#f3f5fa';c.banner??={visible:true,showGreeting:true,title:'欢迎回到工作空间',subtitle:''};c.pages??=[{id:'main',title:'工作首页'}]
 c.widgets=c.widgets.map((w:any)=>({pageId:c.pages[0].id,desktopVisible:true,showHeader:true,height:0,tone:'card',audience:[],sourceId:'',mode:'',query:'',blocks:[],imageId:'',...w}));return c
}
export function setPortalWidgetSpan(widget:any,span:number,desktop:boolean){
 widget.span=span
 if(desktop)(widget.appearance??={}).useDesktopSpan=true
}
export function desktopCardSize(w:any){
 return w.appearance?.useDesktopSpan?{'--pc-card-span':w.span,'--pc-card-flex':'0 0 calc((100% + var(--pc-gap)) / var(--pc-columns,12) * var(--pc-card-span) - var(--pc-gap))'}:{}
}
export function widgetStyle(w:any,mobile=false){return {...(!mobile&&desktopCardSize(w)),'--widget-accent':w.appearance?.accent||'#3567bd',gridColumn:mobile?'1 / -1':'span '+w.span,height:!mobile&&w.height?w.height+'px':undefined,'--widget-background':w.tone==='soft'?'color-mix(in srgb,var(--widget-accent) 9%,var(--sys-surface,var(--portal-card-surface,#fff)))':w.tone==='plain'?'transparent':'var(--portal-card-surface,#fff)','--widget-border':w.tone==='plain'?'transparent':'var(--portal-card-border,#e3eaf4)'}}
