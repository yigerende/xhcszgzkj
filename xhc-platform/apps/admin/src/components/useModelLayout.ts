import {computed,onBeforeUnmount,onMounted,ref,type Ref} from 'vue'
import {MAX_MODEL_COLUMNS,type ModelDefinition,type ModelField} from '../../../../packages/shared/model-api'
import {reportLayoutActivity} from '../../../../packages/shared/activity'

/** Resize only the local draft, at column boundaries; save/publish remain explicit. */
export function useModelLayout(model:Ref<ModelDefinition|undefined>,selected:Ref<number>,writable:Ref<boolean>,busy:Ref<boolean>){
 const columns=computed(()=>model.value?.schema.columns??2),resizing=ref(-1)
 let gesture:{field:ModelField;original:ModelField['width'];x:number;step:number;pointer:number;handle:HTMLElement}|undefined
 const span=(value:number)=>Math.max(1,Math.min(columns.value,Math.round(value))) as ModelField['width']
 function setColumns(value:number){
  if(!model.value||!writable.value||busy.value||gesture||!Number.isInteger(value)||value<1||value>MAX_MODEL_COLUMNS||value===columns.value)return
  model.value.schema.columns=value
  for(const f of model.value.schema.fields)f.width=span(f.width)
  reportLayoutActivity('change')
 }
 function setWidth(value:number){
  const f=model.value?.schema.fields[selected.value]
  if(!f||!writable.value||busy.value||gesture||!Number.isInteger(value)||value<1||value>columns.value)return
  const next=span(value);if(f.width===next)return
  f.width=next;reportLayoutActivity('change')
 }
 function startResize(event:PointerEvent,index:number){
  if(!writable.value||busy.value||event.button!==0||gesture)return
  const field=model.value?.schema.fields[index],handle=event.currentTarget as HTMLElement,grid=handle.closest('.studio-field-grid')
  if(!field||!grid)return
  event.preventDefault();selected.value=index
  const gap=parseFloat(getComputedStyle(grid).columnGap)||0
  gesture={field,original:field.width,x:event.clientX,step:(grid.getBoundingClientRect().width+gap)/columns.value,pointer:event.pointerId,handle}
  resizing.value=index;handle.focus();handle.setPointerCapture(event.pointerId)
 }
 function resize(event:PointerEvent){
  if(!gesture||gesture.pointer!==event.pointerId)return
  event.preventDefault()
  gesture.field.width=span(gesture.original+(event.clientX-gesture.x)/gesture.step)
 }
 function finishResize(cancel=false){
  if(!gesture)return
  const g=gesture;gesture=undefined;resizing.value=-1
  const changed=g.field.width!==g.original
  if(cancel)g.field.width=g.original
  if(g.handle.hasPointerCapture(g.pointer))g.handle.releasePointerCapture(g.pointer)
  if(cancel||changed)reportLayoutActivity(cancel?'cancel':'change')
 }
 function endResize(event:PointerEvent){if(gesture?.pointer===event.pointerId){resize(event);finishResize()}}
 function resizeKey(event:KeyboardEvent,index:number){
  if(event.key==='Escape'){event.preventDefault();finishResize(true);return}
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return
  event.preventDefault();selected.value=index
  const f=model.value?.schema.fields[index];if(!f)return
  setWidth(event.key==='Home'?1:event.key==='End'?columns.value:f.width+(event.key==='ArrowRight'?1:-1))
 }
 function cancel(){finishResize(true)}
 onMounted(()=>window.addEventListener('blur',cancel))
 onBeforeUnmount(()=>{cancel();window.removeEventListener('blur',cancel)})
 return {columns,resizing,setColumns,setWidth,startResize,resize,endResize,finishResize,resizeKey}
}
