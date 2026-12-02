import catalogue from '../../server/src/main/resources/management/pages.json'
export const managementPages=catalogue
export function managementPath(path:string){
 const query=path.indexOf('?'),base=query<0?path:path.slice(0,query),suffix=query<0?'':path.slice(query)
 const page=managementPages.find(p=>p.adminPath===base)
 return page?'/manage/'+page.key+suffix:'/no-access'
}
