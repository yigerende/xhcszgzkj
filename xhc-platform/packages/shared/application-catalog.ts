import type {Menu} from './auth'
export type ApplicationEntry = Menu & {path:string;category:string}
export type ApplicationGroup = {id:string;name:string;icon:string;items:ApplicationEntry[]}
/** Presentation of the server-authorized menu snapshot; never adds grants or routes. */
export function applicationCatalog(menus:Menu[],query=''):ApplicationGroup[]{
  const byId=new Map(menus.map(m=>[m.id,m])),groups=new Map<string,ApplicationGroup>()
  const ordered=[...menus].sort((a,b)=>a.sortOrder-b.sortOrder||a.id.localeCompare(b.id))
  for(const item of ordered){
    if(!item.path||item.displayArea==='HIDDEN'||item.pageKey==='applications')continue
    if(item.pageKey==='workspace'&&menus.some(m=>m.parentId===item.id&&m.displayArea!=='HIDDEN'))continue
    const chain:Menu[]=[item],seen=new Set([item.id]);let current=item
    while(current.parentId){const parent=byId.get(current.parentId);if(!parent||seen.has(parent.id)){chain.length=0;break}seen.add(parent.id);chain.unshift(parent);current=parent}
    if(!chain.length||chain.some(m=>m.displayArea==='HIDDEN'))continue
    const root=chain[0]!,category=chain.slice(1,-1).map(m=>m.name).join(' / ')
    const needle=query.trim().toLocaleLowerCase()
    if(needle&&![item.name,root.name,category,item.description].join(' ').toLocaleLowerCase().includes(needle))continue
    if(!groups.has(root.id))groups.set(root.id,{id:root.id,name:root.name,icon:root.icon,items:[]})
    const group=groups.get(root.id)!
    if(!group.items.some(m=>m.path===item.path))group.items.push({...item,path:item.path,category})
  }
  return [...groups.values()].sort((a,b)=>(byId.get(a.id)?.sortOrder||0)-(byId.get(b.id)?.sortOrder||0))
}
