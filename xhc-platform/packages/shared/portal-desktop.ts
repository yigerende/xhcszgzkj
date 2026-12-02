export const desktopLayouts = [
  {id:'panorama', name:'A · 电力全景'},
  {id:'finance', name:'B · 深蓝财务分析'},
  {id:'hub', name:'C · 浅蓝运营中心'},
  {id:'erp', name:'D · 蓝紫 ERP 综合台'},
  {id:'marketing', name:'营销分析'}
] as const

export function activeDesktopLayout(config:any, mobile?:boolean) {
  return mobile ? undefined : desktopLayouts.find(layout => layout.id === config?.desktopLayout)?.id
}

/** Project already-authorized widgets into an additional PC topic using the same source ID. */
export function desktopPageWidgets(widgets:any[], page:string, includeOtherPages=false) {
  return widgets.filter(w => w.desktopVisible !== false).flatMap(w => {
    if (w.pageId === page) return [w]
    const mirror = w.appearance?.desktopMirror
    if (mirror?.page !== page) {
      return includeOtherPages ? [{...w,appearance:{...w.appearance,desktopRegion:'more'}}] : []
    }
    return [{...w, appearance:{...w.appearance,desktopTitle:mirror.title || w.title,
      desktopRegion:'ledger',desktopOrder:mirror.order,desktopPanel:mirror.panel}}]
  })
}

export function desktopRegion(widget:any) {
  const region = widget.appearance?.desktopRegion
  return region && region !== 'auto' ? region : widget.appearance?.overviewRegion
}

export function headlineMetrics(metrics:any[], widget:any, desktop?:boolean) {
  const selected:string[]|undefined = desktop ? widget.appearance?.desktopMetrics : undefined
  if (!selected?.length) return metrics.slice(0, widget.appearance?.headlineCount || 8)
  return selected.map(id => metrics.find(metric => metric.id === id)).filter(Boolean)
}
