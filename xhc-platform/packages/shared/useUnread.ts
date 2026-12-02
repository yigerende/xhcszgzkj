import {ref,watch,onBeforeUnmount} from 'vue'
import {api} from './api'
import {useAuth} from './auth'
const unread=ref(0)
export function messagesChanged(){window.dispatchEvent(new Event('xhc-messages-changed'))}
/** One owner per shell; no permission cache, paused when hidden, bounded failure backoff. */
export function useUnread(owner=false){
 const auth=useAuth();let timer:ReturnType<typeof setTimeout>|undefined,controller:AbortController|undefined,sequence=0,failures=0
 async function refresh(){clearTimeout(timer);controller?.abort();const n=++sequence;if(!auth.can('messages:read')){unread.value=0;return}if(document.hidden)return;controller=new AbortController();try{const r=await api('/messages/summary',{signal:controller.signal});if(n===sequence){unread.value=r.unread;failures=0}}catch{if(n===sequence){unread.value=0;failures=Math.min(failures+1,3)}}finally{if(owner&&n===sequence)timer=setTimeout(refresh,15000*2**failures)}}
 if(owner){watch([()=>auth.user?.username,()=>auth.can('messages:read')],()=>{unread.value=0;void refresh()},{immediate:true});window.addEventListener('focus',refresh);document.addEventListener('visibilitychange',refresh);window.addEventListener('xhc-messages-changed',refresh);onBeforeUnmount(()=>{sequence++;clearTimeout(timer);controller?.abort();window.removeEventListener('focus',refresh);document.removeEventListener('visibilitychange',refresh);window.removeEventListener('xhc-messages-changed',refresh)})}
 return {unread,refresh}
}
