import type {User} from './auth'
export function messageTarget(r:any,user:User|null){
 if(!r.target_id)return null
 const keys:Record<string,string[]>={NOTICE:['notices'],CALENDAR:['calendar'],DELEGATION:['delegations'],FLOW:['tasks','requests']}
 const key=(keys[r.target_type]||[]).find(k=>user?.menus.some(m=>m.pageKey===k&&m.path)),path=user?.menus.find(m=>m.pageKey===key)?.path
 if(!path)return null
 const query=r.target_type==='NOTICE'?{notice:r.target_id}:r.target_type==='CALENDAR'?{event:r.target_id}:r.target_type==='FLOW'?{run:r.target_id}:{}
 return {path,query}
}
