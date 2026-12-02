import { computed, nextTick, onBeforeUnmount, reactive, ref, type Ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../../../../packages/shared/api'
import { reportLayoutActivity } from '../../../../packages/shared/activity'

type Menu = {id:string;name:string;kind:string;parentId:string|null;version:number;sortOrder:number;pageKey:string|null;path:string|null}
type Drop = {id:string;position:'before'|'after'|'inside';parentId:string|null;beforeId:string|null;valid:boolean;message:string}
type RowGeometry = {element:HTMLElement;menu:Menu;rect:DOMRect}
type Press = {id:number;row:Menu;button:HTMLElement;startX:number;startY:number;x:number;y:number}

export function useMenuMove(menus:Ref<Menu[]>, enabled:Ref<boolean>, reload:()=>Promise<void>, apply:(rows:Menu[])=>void) {
  const moving=ref(false)
  // Only the feedback component consumes this state; pointer movement never invalidates the table render.
  const feedback=reactive({active:false,message:'',invalid:false})
  const moveDialog=ref(false), movingRow=ref<Menu|null>(null), targetParent=ref(''), beforeId=ref('')
  const hasChildren=(id:string)=>menus.value.some(m=>m.parentId===id)
  const descendant=(id:string,source:string)=>{const seen=new Set<string>();let cursor:string|null=id;while(cursor&&!seen.has(cursor)){if(cursor===source)return true;seen.add(cursor);cursor=menus.value.find(m=>m.id===cursor)?.parentId||null}return false}
  const availableParents=computed(()=>menus.value.filter(m=>!movingRow.value||!descendant(m.id,movingRow.value.id)))
  const destinationSiblings=computed(()=>menus.value.filter(m=>m.parentId===(targetParent.value||null)&&m.id!==movingRow.value?.id))
  let press:Press|null=null,active=false,frame=0,previousFrame=0,geometryDirty=true,skipClick=false
  let table:HTMLElement|null=null,ghost:HTMLElement|null=null,sourceElement:HTMLElement|null=null
  let landing:Drop|null=null,landingElement:HTMLElement|null=null,geometry:RowGeometry[]=[]
  let scrollParents:HTMLElement[]=[],snapshot:Menu[]=[],sourceHasChildren=false
  let rowAnimations:Animation[]=[]

  function readGeometry(){
    const byId=new Map(snapshot.map(menu=>[menu.id,menu]))
    geometry=[]
    table?.querySelectorAll<HTMLElement>('tbody tr').forEach(element=>{
      const id=element.querySelector<HTMLElement>('[data-menu-id]')?.dataset.menuId
      const menu=id?byId.get(id):undefined,rect=element.getBoundingClientRect()
      if(menu&&rect.height>0)geometry.push({element,menu,rect})
    })
    geometry.sort((a,b)=>a.rect.top-b.rect.top);geometryDirty=false
  }
  function locate(x:number,y:number):{drop:Drop;element:HTMLElement}|null {
    if(!press)return null
    if(document.elementFromPoint(x,y)?.closest('.menu-tree-table')!==table)return null
    if(geometryDirty)readGeometry()
    let low=0,high=geometry.length-1,candidate:RowGeometry|undefined
    while(low<=high){const mid=(low+high)>>1,row=geometry[mid]!;if(y<row.rect.top)high=mid-1;else if(y>row.rect.bottom)low=mid+1;else{candidate=row;break}}
    if(!candidate||x<candidate.rect.left||x>candidate.rect.right||candidate.menu.id===press.row.id)return null
    const {menu:row,rect,element}=candidate,ratio=(y-rect.top)/rect.height
    const position=ratio<.25?'before':ratio>.75?'after':'inside'
    if(landing?.id===row.id&&landing.position===position)return {drop:landing,element}
    const parentId=position==='inside'?row.id:row.parentId
    const siblings=snapshot.filter(m=>m.parentId===parentId&&m.id!==press!.row.id)
    const beforeId=position==='inside'?null:position==='before'?row.id:siblings[siblings.findIndex(m=>m.id===row.id)+1]?.id||null
    const invalid=parentId&&descendant(parentId,press.row.id)?'不能移入自身或自己的下级':''
    const message=invalid||(position==='inside'?`移入「${row.name}」，成为其下级菜单`:`移到「${row.name}」${position==='before'?'之前':'之后'} · ${parentId?'左侧菜单':'顶部菜单'}`)
    return {drop:{id:row.id,position,parentId,beforeId,valid:!invalid,message},element}
  }
  function paintLanding(next:ReturnType<typeof locate>){
    if((next?.drop||null)===landing&&(next?.element||null)===landingElement)return
    if(landingElement&&landing)landingElement.classList.remove(`menu-drop-${landing.valid?landing.position:'invalid'}`)
    landing=next?.drop||null;landingElement=next?.element||null
    if(landingElement&&landing)landingElement.classList.add(`menu-drop-${landing.valid?landing.position:'invalid'}`)
    feedback.message=landing?.message||'拖到菜单行前后调整顺序，拖入任意菜单调整归属；Esc 取消'
    feedback.invalid=!!landing&&!landing.valid
    ghost?.classList.toggle('is-invalid',feedback.invalid)
  }
  function scrollNearEdge(delta:number){
    if(!press)return
    for(const element of scrollParents){
      const root=element===document.scrollingElement
      const rect=root?{top:0,bottom:innerHeight,left:0,right:innerWidth}:element.getBoundingClientRect()
      if(press.x<rect.left||press.x>rect.right||press.y<rect.top||press.y>rect.bottom)continue
      const edge=56,distance=press.y<rect.top+edge?press.y-rect.top-edge:press.y>rect.bottom-edge?press.y-rect.bottom+edge:0
      const movement=Math.max(-1,Math.min(1,distance/edge))*delta*.65
      if(!movement)continue
      const old=element.scrollTop;element.scrollTop+=movement
      if(old!==element.scrollTop){geometryDirty=true;break}
    }
  }
  function draw(now:number){
    frame=0
    if(!active||!press)return
    if(!enabled.value){cancelDrag();return}
    scrollNearEdge(Math.min(previousFrame?now-previousFrame:16,32));previousFrame=now
    paintLanding(locate(press.x,press.y))
    // A compositor transform is the only per-frame visual write while the landing is unchanged.
    if(ghost)ghost.style.transform=`translate3d(${Math.max(0,Math.min(press.x+16,innerWidth-280))}px,${Math.min(press.y+14,innerHeight-60)}px,0)`
    frame=requestAnimationFrame(draw)
  }
  function beginDrag(){
    if(!press)return
    active=true;snapshot=menus.value.slice();sourceHasChildren=hasChildren(press.row.id)
    table=press.button.closest<HTMLElement>('.menu-tree-table')
    rowAnimations.forEach(animation=>animation.cancel());rowAnimations=[]
    sourceElement=press.button.closest<HTMLElement>('tbody tr')||null
    sourceElement?.classList.add('menu-drag-source')
    scrollParents=[]
    for(let parent=table?.parentElement;parent;parent=parent.parentElement){
      if(parent.scrollHeight>parent.clientHeight&&/(auto|scroll)/.test(getComputedStyle(parent).overflowY))scrollParents.push(parent)
    }
    if(document.scrollingElement&&!scrollParents.includes(document.scrollingElement as HTMLElement))scrollParents.push(document.scrollingElement as HTMLElement)
    ghost=document.createElement('div');ghost.className='menu-drag-preview';ghost.setAttribute('aria-hidden','true')
    const name=document.createElement('b');name.textContent=press.row.name
    const detail=document.createElement('span');detail.textContent=sourceHasChildren?'整体移动模块及下级菜单':'移动菜单'
    ghost.append(name,detail);document.body.appendChild(ghost)
    document.body.classList.add('menu-is-dragging')
    feedback.active=true;feedback.message='拖动菜单选择目标位置，Esc 取消'
    geometryDirty=true;previousFrame=0
    press.button.setPointerCapture(press.id)
    reportLayoutActivity('change')
    frame=requestAnimationFrame(draw)
  }
  function pointerDown(row:Menu,event:PointerEvent){
    if(!enabled.value||moving.value||!event.isPrimary||event.button!==0)return
    skipClick=false
    press={id:event.pointerId,row,button:event.currentTarget as HTMLElement,startX:event.clientX,startY:event.clientY,x:event.clientX,y:event.clientY}
    document.addEventListener('pointermove',pointerMove,{passive:false})
    document.addEventListener('pointerup',pointerUp)
    document.addEventListener('pointercancel',cancelDrag)
    document.addEventListener('keydown',escapeDrag)
    document.addEventListener('scroll',invalidateGeometry,true)
    window.addEventListener('resize',invalidateGeometry)
    window.addEventListener('blur',cancelDrag)
  }
  function pointerMove(event:PointerEvent){
    if(!press||event.pointerId!==press.id)return
    press.x=event.clientX;press.y=event.clientY
    if(!active&&Math.hypot(press.x-press.startX,press.y-press.startY)>=6)beginDrag()
    if(active)event.preventDefault()
  }
  function cleanDrag(){
    cancelAnimationFrame(frame);frame=0
    document.removeEventListener('pointermove',pointerMove);document.removeEventListener('pointerup',pointerUp)
    document.removeEventListener('pointercancel',cancelDrag);document.removeEventListener('keydown',escapeDrag)
    document.removeEventListener('scroll',invalidateGeometry,true);window.removeEventListener('resize',invalidateGeometry)
    window.removeEventListener('blur',cancelDrag)
    if(press?.button.hasPointerCapture(press.id))press.button.releasePointerCapture(press.id)
    sourceElement?.classList.remove('menu-drag-source');sourceElement=null
    paintLanding(null);ghost?.remove();ghost=null;table=null;geometry=[];scrollParents=[]
    document.body.classList.remove('menu-is-dragging');feedback.active=false;feedback.message='';feedback.invalid=false
    active=false;press=null
  }
  function cancelDrag(){
    if(active){reportLayoutActivity('cancel');skipClick=true}
    cleanDrag()
  }
  function pointerUp(event:PointerEvent){
    if(!press||event.pointerId!==press.id)return
    const id=press.row.id,wasActive=active
    const destination=wasActive&&enabled.value?locate(event.clientX,event.clientY)?.drop:null
    if(wasActive){event.preventDefault();skipClick=true}
    cleanDrag()
    if(wasActive){
      reportLayoutActivity(destination?.valid?'change':'cancel')
      if(destination?.valid)void persist(id,destination.parentId,destination.beforeId)
    }
  }
  function escapeDrag(event:KeyboardEvent){if(event.key==='Escape'){event.preventDefault();cancelDrag()}}
  function invalidateGeometry(){geometryDirty=true}
  onBeforeUnmount(()=>{cancelDrag();rowAnimations.forEach(animation=>animation.cancel())})

  function preview(id:string,parentId:string|null,beforeId:string|null){
    const rows=menus.value,source=rows.find(m=>m.id===id)
    if(!source)return rows
    const destination=rows.filter(m=>m.parentId===parentId&&m.id!==id)
    const index=beforeId?destination.findIndex(m=>m.id===beforeId):destination.length
    if(index<0)return rows
    destination.splice(index,0,source)
    const orders=new Map<string,number>()
    const order=(siblings:Menu[])=>siblings.forEach((m,i)=>orders.set(m.id,(i+1)*(siblings.length<=999?10:1)))
    order(destination)
    if(parentId!==source.parentId)order(rows.filter(m=>m.parentId===source.parentId&&m.id!==id))
    return rows.map(row=>row.id===id?{...row,parentId,kind:parentId?'SIDE_MENU':'TOP_MENU',sortOrder:orders.get(id)!,
      pageKey:row.pageKey||(parentId?'workspace':null),path:row.path||(parentId?'/workspace/'+row.id.replaceAll(':','-'):null)}:
      orders.has(row.id)?{...row,sortOrder:orders.get(row.id)!}:row).sort((a,b)=>a.sortOrder-b.sortOrder||a.id.localeCompare(b.id))
  }
  function animateApply(rows:Menu[]){
    const old=new Map<string,number>()
    document.querySelectorAll<HTMLElement>('.menu-tree-table tbody tr').forEach(el=>{
      const id=el.querySelector<HTMLElement>('[data-menu-id]')?.dataset.menuId
      if(id)old.set(id,el.getBoundingClientRect().top)
    })
    rowAnimations.forEach(animation=>animation.cancel());rowAnimations=[]
    apply(rows)
    if(matchMedia('(prefers-reduced-motion: reduce)').matches)return
    void nextTick(()=>document.querySelectorAll<HTMLElement>('.menu-tree-table tbody tr').forEach(el=>{
      const id=el.querySelector<HTMLElement>('[data-menu-id]')?.dataset.menuId,previous=id?old.get(id):undefined
      if(previous===undefined)return
      const delta=previous-el.getBoundingClientRect().top
      if(delta&&Math.abs(delta)<innerHeight)rowAnimations.push(el.animate([{transform:`translateY(${delta}px)`},{transform:'translateY(0)'}],{duration:180,easing:'ease-out'}))
    }))
  }
  async function persist(id:string,parentId:string|null,beforeId:string|null){
    if(!enabled.value||moving.value)return
    const previous=menus.value,versions=previous.map(m=>({id:m.id,version:m.version}))
    moving.value=true
    animateApply(preview(id,parentId,beforeId))
    try{
      const result=await api('/admin/menus/move',{method:'POST',body:JSON.stringify({id,parentId,beforeId,versions})})
      moveDialog.value=false
      ElMessage.success(result.moved?'菜单位置已保存':'菜单已在该位置')
    }catch(e){animateApply(previous);ElMessage.error((e as Error).message)}
    finally{try{await reload()}finally{moving.value=false}}
  }
  function openMove(row:Menu,event:MouseEvent){
    if((skipClick&&event.detail!==0)||!enabled.value||moving.value)return
    movingRow.value=row;targetParent.value=row.parentId||''
    const siblings=menus.value.filter(m=>m.parentId===row.parentId)
    beforeId.value=siblings[siblings.findIndex(m=>m.id===row.id)+1]?.id||''
    moveDialog.value=true
  }
  async function confirmMove(){if(movingRow.value)await persist(movingRow.value.id,targetParent.value||null,beforeId.value||null)}
  return {moving,feedback,pointerDown,openMove,moveDialog,movingRow,targetParent,beforeId,availableParents,destinationSiblings,confirmMove}
}
