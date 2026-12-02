export function openFlowDocument(id:string,source:'draft'|'active'|`version:${number}`,test=false){
 const url=new URL(window.location.href)
 url.search='';url.hash='';url.searchParams.set('view',test?'flow-test':'flow-preview')
 url.searchParams.set('flow',id);url.searchParams.set('source',source)
 window.open(url.href,'_blank','noopener,noreferrer')
}
