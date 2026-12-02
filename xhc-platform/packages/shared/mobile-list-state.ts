import {nextTick,onBeforeUnmount,watch} from 'vue'
import {useRoute,type Router,type RouteLocationRaw,type RouteLocationNormalizedLoaded} from 'vue-router'
import {useAuth} from './auth'

// Only navigation preferences live in memory. Never cache business rows, forms or grants.
type State={value:Record<string,unknown>;scroll:number}
const states=new Map<string,State>()
let identity=''
export function forgetListState(actor:string,path:string){
 const prefix=actor+':'+path+':'
 for(const key of states.keys())if(key.startsWith(prefix))states.delete(key)
}
export function useMobileListState(enabled:boolean,read:()=>Record<string,unknown>,apply:(value:any)=>void){
 const route=useRoute(),auth=useAuth(),user=auth.user?.username||''
 if(identity!==user){states.clear();identity=user}
 const routeKey=()=>user+':'+route.path+':'+String(route.query.view||'')
 let activeKey=routeKey()
 const key=()=>activeKey
 const saved=enabled?states.get(key()):undefined
 if(saved)apply(structuredClone(saved.value))
 let restoreScroll=saved?.scroll,disposed=false,frame=0
 function save(){if(!enabled||auth.user?.username!==user)return;const value=JSON.parse(JSON.stringify(read()));states.delete(key());states.set(key(),{value,scroll:window.scrollY});if(states.size>30)states.delete(states.keys().next().value!)}
 async function restore(){if(!enabled||restoreScroll===undefined||disposed)return;await nextTick();const top=restoreScroll;restoreScroll=undefined;frame=requestAnimationFrame(()=>{if(!disposed)window.scrollTo({top,behavior:'instant'})})}
 function activate(){activeKey=routeKey();const previous=enabled?states.get(activeKey):undefined;if(previous){apply(structuredClone(previous.value));restoreScroll=previous.scroll}}
 function prepareReturn(){restoreScroll=states.get(key())?.scroll}
 watch(()=>auth.user?.username,()=>{if(auth.user?.username!==user){states.clear();identity=''}})
 onBeforeUnmount(()=>{disposed=true;cancelAnimationFrame(frame)})
 return {save,restore,prepareReturn,activate}
}
export function openMobileBusiness(router:Router,route:RouteLocationNormalizedLoaded,target:RouteLocationRaw){
 const resolved=router.resolve(target)
 return router.push({path:resolved.path,query:resolved.query,hash:resolved.hash,state:{xhcReturn:route.fullPath}})
}
export function returnFromBusiness(router:Router,fallback:string){
 const state=window.history.state
 if(typeof state?.xhcReturn==='string'&&state.xhcReturn.startsWith('/')&&!state.xhcReturn.startsWith('//')&&state.back===state.xhcReturn){router.back();return Promise.resolve()}
 return router.replace({path:fallback})
}
