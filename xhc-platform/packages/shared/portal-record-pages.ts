import {api,ApiError} from './api'
import type {PageResult} from './pagination'

// Coalesce sibling cards mounted in the same Vue render. Discard the queue before
// sending, so a later visit, refresh or different user always performs a fresh read.
type Item={widget:string;signal:AbortSignal;resolve:(page:PageResult<any>)=>void;reject:(error:unknown)=>void}
type Entry={page?:PageResult<any>;status?:number;message?:string}
const pending=new Map<string,Item[]>()

async function dispatch(url:string,items:Item[]){
  const live=items.filter(item=>!item.signal.aborted)
  for(const item of items)if(item.signal.aborted)item.reject(item.signal.reason)
  if(!live.length)return
  const controller=new AbortController()
  const cancel=()=>{if(live.every(item=>item.signal.aborted))controller.abort()}
  for(const item of live)item.signal.addEventListener('abort',cancel)
  try{
    const ids=[...new Set(live.map(item=>item.widget))].map(encodeURIComponent).join(',')
    const result=await api<Record<string,Entry>>(url+'&widgets='+ids,{signal:controller.signal})
    for(const item of live){
      const data=result[item.widget]
      if(item.signal.aborted)item.reject(item.signal.reason)
      else if(data?.page)item.resolve(data.page)
      else item.reject(new ApiError(data?.status||404,data?.message||'当前组件不可访问'))
    }
  }catch(error){for(const item of live)item.reject(error)}
  finally{for(const item of live)item.signal.removeEventListener('abort',cancel)}
}

export function readPortalRecordPage(portal:string,widget:string,month:string,desktop:boolean,signal:AbortSignal){
  const params=new URLSearchParams({desktop:String(desktop)})
  if(month)params.set('month',month)
  const url='/portal/'+encodeURIComponent(portal)+'/record-pages?'+params
  return new Promise<PageResult<any>>((resolve,reject)=>{
    let group=pending.get(url)
    if(!group){
      group=[]
      pending.set(url,group)
      const items=group
      queueMicrotask(()=>{
        pending.delete(url)
        for(let i=0;i<items.length;i+=16)void dispatch(url,items.slice(i,i+16))
      })
    }
    group.push({widget,signal,resolve,reject})
  })
}
