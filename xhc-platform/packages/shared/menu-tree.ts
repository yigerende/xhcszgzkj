import type {Menu} from './auth'
export function rootMenu(menus:Menu[],id?:string):Menu|undefined {
  const byId=new Map(menus.map(m=>[m.id,m])),seen=new Set<string>()
  let current=id?byId.get(id):undefined
  while(current?.parentId&&!seen.has(current.id)){seen.add(current.id);current=byId.get(current.parentId)}
  return current
}
export function menuDescendants(menus:Menu[],id:string):Menu[]{
  const children=new Map<string,Menu[]>()
  for(const menu of menus){
    if(!menu.parentId)continue
    let siblings=children.get(menu.parentId)
    if(!siblings){siblings=[];children.set(menu.parentId,siblings)}
    siblings.push(menu)
  }
  const result:Menu[]=[],seen=new Set<string>([id]),queue=[id]
  for(let i=0;i<queue.length;i++){for(const m of children.get(queue[i]!)||[])if(!seen.has(m.id)){seen.add(m.id);result.push(m);queue.push(m.id)}}
  return result
}
