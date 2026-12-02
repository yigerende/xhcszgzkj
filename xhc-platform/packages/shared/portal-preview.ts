import {inject,type InjectionKey} from 'vue'

export type PreviewField = {label:string;value?:string|number|null}
export type PortalPreview = {
 title:string
 section:string
 fields:PreviewField[]
 open:()=>unknown
 noticeId?:string
 action?:string
}
export const portalPreviewKey:InjectionKey<(data:PortalPreview)=>void>=Symbol('portal-preview')
export function usePortalPreview(){
 return inject(portalPreviewKey,(data:PortalPreview)=>{void data.open()})
}
