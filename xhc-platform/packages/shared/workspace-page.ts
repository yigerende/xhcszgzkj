import {shallowRef} from 'vue'
import type {RouteLocationNormalizedLoaded} from 'vue-router'

type Destination = Pick<RouteLocationNormalizedLoaded, 'path' | 'query'>

export function workspacePageKey({path, query}: Destination) {
  const publishedPortal=path.match(/^\/portals\/([a-zA-Z0-9_-]{1,128})$/)
  if(publishedPortal)return '/?portal='+publishedPortal[1]
  const fields = path === '/' ? ['portal']
    : path === '/notices' ? ['notice']
    : /^\/(ledger|model-view|crm)\//.test(path) || path === '/records' ? ['model', 'view', 'record']
    : []
  const params = new URLSearchParams()
  for (const field of fields) {
    const value = query[field]
    if (typeof value === 'string' && /^[a-zA-Z0-9_-]{1,128}$/.test(value)) params.set(field, value)
  }
  return params.size ? path + '?' + params.toString() : path
}

// Captions come from records and layouts the server has authorized in this session.
export const workspaceCaption = shallowRef<{actor:string; id:string; title:string}>()
export function setWorkspaceCaption(actor:string|undefined, route:Destination, title:string|undefined) {
  if (actor && title?.trim()) workspaceCaption.value = {actor, id:workspacePageKey(route), title:title.trim()}
}

export type TabCloseMode = 'current' | 'others' | 'left' | 'right' | 'all'

export function closableTabs<T extends {id:string}>(tabs:T[], home:string, anchor:string, mode:TabCloseMode) {
  const pivot = tabs.findIndex(tab => tab.id === anchor)
  if (pivot < 0) return []
  return tabs.filter((tab, index) => {
    if (tab.id === home) return false
    switch (mode) {
      case 'current': return index === pivot
      case 'others': return index !== pivot
      case 'left': return index < pivot
      case 'right': return index > pivot
      case 'all': return true
    }
  })
}
