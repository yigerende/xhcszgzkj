import {ref,watch,onBeforeUnmount,type Ref} from 'vue'
import {api,ApiError} from './api'
import {useAuth} from './auth'
/** Store identifiers only. Consumers must resolve them through the current authorized source. */
export function usePersonalPins(key:Ref<string>){
 const favorites=ref<string[]>([]),recent=ref<string[]>([]),error=ref(''),ready=ref(false)
 const auth=useAuth()
 let generation=0,version=0,queue=Promise.resolve(),disposed=false
 watch([key,()=>auth.user?.username],async ([value])=>{const n=++generation;ready.value=false;favorites.value=[];recent.value=[];try{const r=await api('/preferences?'+new URLSearchParams({key:value}));if(n!==generation||disposed)return;version=r.version;favorites.value=(r.value.favorites||[]).filter((x:unknown)=>typeof x==='string');recent.value=(r.value.recent||[]).filter((x:unknown)=>typeof x==='string');ready.value=true}catch(e){if(n===generation)error.value=(e as Error).message}},{immediate:true})
 function change(id:string,pin:boolean){const n=generation,k=key.value;if(!ready.value)return Promise.resolve();const target=pin?favorites:recent;const add=!pin||!target.value.includes(id);target.value=add?[id,...target.value.filter(x=>x!==id)].slice(0,20):target.value.filter(x=>x!==id)
  queue=queue.then(async()=>{if(disposed||n!==generation)return;error.value='';for(let retry=0;retry<2;retry++){try{const r=await api('/preferences',{method:'PUT',body:JSON.stringify({key:k,version,value:{favorites:favorites.value,recent:recent.value}})});if(n===generation)version=r.version;return}catch(e){if(e instanceof ApiError&&e.status===409&&retry===0){const r=await api('/preferences?'+new URLSearchParams({key:k}));if(n!==generation)return;version=r.version;const server=(pin?r.value.favorites:r.value.recent)||[];target.value=add?[id,...server.filter((x:string)=>x!==id)].slice(0,20):server.filter((x:string)=>x!==id)}else throw e}}}).catch(e=>{if(n===generation)error.value=(e as Error).message})
  return queue
 }
 onBeforeUnmount(()=>{disposed=true;generation++})
 return {favorites,recent,error,ready,toggle:(id:string)=>change(id,true),visit:(id:string)=>change(id,false)}
}
