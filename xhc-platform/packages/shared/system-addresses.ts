import {ref} from 'vue'
import {api} from './api'
type Surface='pc'|'admin'|'mobile'|'agent_pc'|'agent_mobile'
const addresses=ref<Record<string,string>>({})
let pending:Promise<void>|undefined,loaded=false
export async function loadSystemAddresses(force=false){
 if(loaded&&!force)return
 if(pending)return pending
 pending=api<Record<string,string>>('/system-addresses').then(value=>{addresses.value=value;loaded=true}).catch(()=>{}).finally(()=>pending=undefined)
 return pending
}
export function systemUrl(surface:Surface):string{
 const configured=addresses.value[surface+'_url']
 if(configured)return configured.replace(/\/$/,'')
 if(!import.meta.env.DEV||!['localhost','127.0.0.1','[::1]'].includes(location.hostname))return ''
 const ports={pc:5173,admin:15174,mobile:15175,agent_pc:15179,agent_mobile:15180}
 return `${location.protocol}//${location.hostname}:${ports[surface]}${surface==='mobile'?'/m':surface==='agent_pc'?'/assistant':surface==='agent_mobile'?'/m/assistant':''}`
}
