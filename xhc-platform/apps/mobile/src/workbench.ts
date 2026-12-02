import type {MobileApplication,User} from '../../../packages/shared/auth'
export function rememberDesk(user:User,app:MobileApplication){try{sessionStorage.setItem('mobile-desk:'+user.username,app.id)}catch{/* storage is optional */}}
export function currentDesk(user:User,candidates=user.applications||[]){
 let last='';try{last=sessionStorage.getItem('mobile-desk:'+user.username)||''}catch{/* storage is optional */}
 const desks=candidates.filter(a=>a.mode==='WORKBENCH'&&a.availability!=='PREPARING')
 return desks.find(a=>a.id===last)||desks.find(a=>a.primaryPosition)||desks[0]
}
export function defaultDesk(user:User){
 if(user.mobileHomePath)return user.applications?.find(app=>app.path===user.mobileHomePath)
 const desks=user.applications?.filter(a=>a.mode==='WORKBENCH'&&a.availability!=='PREPARING')||[]
 return desks.find(a=>a.primaryPosition)||desks.find(a=>!a.employee)||desks.find(a=>a.employee)
}

export function homePath(user:User){
 return user.mobileHomePath||defaultDesk(user)?.path||'/applications'
}
