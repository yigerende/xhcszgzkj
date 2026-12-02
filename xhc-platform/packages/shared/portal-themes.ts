/** Built-in presentation only. Never carries layout, audience, or data bindings. */
export const portalThemeSuites = [
 {id:'current',name:'经典 · 当前系统',label:'默认套装',description:'保留当前系统已认可的导航、布局、图标和组件样式。',colors:['#3567bd','#e7effc','#ffffff']},
 {id:'clarity',name:'芯境 2026 · 现代企业',label:'全新套装',description:'纯白与冷蓝、清晰的单层导航、紧凑工作表和轻量门户；桌面与手机统一的精致体验。',colors:['#356be8','#edf3ff','#ffffff']},
 {id:'operations',name:'经营工作台',label:'企业业务套装',description:'紧凑筛选、分色指标、经营图表与业务明细。',colors:['#2464eb','#158d79','#f4f7fb']},
] as const
export type PortalThemeSuite = typeof portalThemeSuites[number]['id']
export function portalThemeSuite(value:unknown):PortalThemeSuite{return value==='operations'||value==='clarity'?value:'current'}
export function desktopPortalBackdrop(config:any,mobile=false){
 if(mobile||!config)return undefined
 return config.desktopBackdrop ?? (config.contentStyle==='fieldReport'?'iceBlue':undefined)
}
export function portalThemeStyle(config:any,suite=portalThemeSuite(config?.themeSuite)){
 return {background:suite!=='current'&&(!config?.background||config.background==='#f3f5fa')?'var(--suite-background,#f5f7fb)':config?.background}
}
