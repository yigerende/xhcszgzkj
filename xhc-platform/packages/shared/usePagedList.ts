import {ref,watch,nextTick,onBeforeUnmount,type Ref} from 'vue'
import {api} from './api'
import {pageQuery,type PageResult} from './pagination'

/** Only the backend selects rows and calculates totals. A filter change starts at page one. */
export function usePagedList<T>(endpoint:()=>string,params:()=>Record<string,string>=()=>({}),options?:{page?:number;pageSize?:number;manualFilters?:boolean},read=(url:string,signal:AbortSignal)=>api<PageResult<T>>(url,{signal})) {
 const result=ref<(PageResult<T>&Record<string,any>)|null>(null)
 const rows=ref<T[]>([]) as Ref<T[]>,page=ref(options?.page||1),pageSize=ref(options?.pageSize||10),total=ref(0),busy=ref(false),error=ref('')
 let controller:AbortController|undefined
 let restoring=false
 async function restore(apply:()=>void){restoring=true;try{apply();await nextTick()}finally{restoring=false}await load()}
 let seq=0,timer:ReturnType<typeof setTimeout>|undefined
 async function load(){clearTimeout(timer);controller?.abort();controller=new AbortController();const url=endpoint();if(!url){seq++;result.value=null;rows.value=[];total.value=0;busy.value=false;error.value='';return}const n=++seq;busy.value=true;error.value='';try{const r=await read(url+(url.includes('?')?'&':'?')+pageQuery(page.value,pageSize.value,params()),controller.signal);if(n!==seq)return;result.value=r;rows.value=r.items;total.value=r.total;if(!r.items.length&&page.value>1){page.value=Math.max(1,Math.ceil(r.total/pageSize.value));await load()}}catch(e){if(n===seq){result.value=null;rows.value=[];total.value=0;error.value=(e as Error).message}}finally{if(n===seq)busy.value=false}}
 watch(()=>[endpoint(),options?.manualFilters?'{}':JSON.stringify(params())],(next,previous)=>{if(restoring)return;seq++;controller?.abort();clearTimeout(timer);if(previous)page.value=1;const old=previous?.[1]?JSON.parse(previous[1]):{},current=JSON.parse(next[1]||'{}');const keys=new Set([...Object.keys(old),...Object.keys(current)]);const changed=[...keys].filter(k=>old[k]!==current[k]);const searchOnly=next[0]===previous?.[0]&&changed.length>0&&changed.every(k=>k==='q');if(next[0]!==previous?.[0]){result.value=null;rows.value=[];total.value=0}busy.value=!!next[0];if(searchOnly)timer=setTimeout(load,200);else void load()},{immediate:true})
 onBeforeUnmount(()=>{seq++;controller?.abort();clearTimeout(timer)})
 return {result,rows,page,pageSize,total,busy,error,load,restore}
}
