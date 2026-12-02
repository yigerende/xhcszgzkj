import type {RouteRecordRaw} from 'vue-router'
import {managementPages} from './management'
const views=import.meta.glob('../../apps/admin/src/views/*.vue')
/** Reuse each lazily loaded management view without the administration shell. */
export const managementRoutes:RouteRecordRaw[]=managementPages.map(p=>({
 path:'/manage/'+p.key,component:views['../../apps/admin/src/views/'+p.view+'.vue'] as NonNullable<RouteRecordRaw['component']>,
 meta:{title:p.name,management:true},
}))
