import {onBeforeUnmount} from 'vue'
import {onBeforeRouteLeave,onBeforeRouteUpdate} from 'vue-router'

/** One guard for route changes, browser navigation, dialog close and refresh. No form data is stored. */
export function useUnsavedChanges(dirty:()=>boolean,confirm:(message:string)=>Promise<boolean>,message='尚有未保存的修改。离开将放弃这些内容，是否继续？',blocked?:()=>boolean){
 let pending:Promise<boolean>|undefined
 function leave(){
  if(blocked?.())return Promise.resolve(false)
  if(!dirty())return Promise.resolve(true)
  return pending??=(confirm(message).catch(()=>false).finally(()=>{pending=undefined}))
 }
 function unload(event:BeforeUnloadEvent){if(dirty()){event.preventDefault();event.returnValue=''}}
 onBeforeRouteLeave(leave)
 onBeforeRouteUpdate(leave)
 window.addEventListener('beforeunload',unload)
 onBeforeUnmount(()=>window.removeEventListener('beforeunload',unload))
 return {leave}
}
