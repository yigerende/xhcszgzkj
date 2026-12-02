import {nextTick,onBeforeUnmount,watch,type Ref,type WatchSource} from 'vue'

/** One bounded compositor animation; it never controls routing or data loading. */
export function useContentMotion(target:Ref<HTMLElement|undefined>,source:WatchSource,enabled:()=>boolean){
 const preference=window.matchMedia('(prefers-reduced-motion: reduce)')
 let animation:Animation|undefined,sequence=0
 const stop=()=>{animation?.cancel();animation=undefined}
 const preferenceChanged=()=>{if(preference.matches)stop()}
 preference.addEventListener('change',preferenceChanged)
 watch([source,enabled],async()=>{
  const n=++sequence;stop();await nextTick()
  if(n!==sequence||!enabled()||preference.matches||!target.value?.animate)return
  animation=target.value.animate([{opacity:.86,translate:'0 3px'},{opacity:1,translate:'0 0'}],{duration:180,easing:'ease-out'})
 })
 onBeforeUnmount(()=>{sequence++;stop();preference.removeEventListener('change',preferenceChanged)})
}
