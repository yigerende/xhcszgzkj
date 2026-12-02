import type {Plugin,Rule,Declaration} from 'postcss'

// Compile legacy literal colours into dark counterparts for first-party CSS.
// No DOM scanning, colour inversion, timers or duplicated runtime stylesheet.
// Third-party components use their supported theme variables. Print and brand
// artwork are intentionally excluded; saturated button/banner backgrounds stay.
function colour(value:string,role:'surface'|'text'|'line'):string{
 if(value.includes('url('))return value
 return value.replace(/#[\da-f]{3,8}\b|\brgba?\([^)]*\)|(?<![\w-])white\b|(?<![\w-])black\b/gi,raw=>{
  let rgb:number[],alpha=1
  if(raw==='white')rgb=[255,255,255]
  else if(raw==='black')rgb=[0,0,0]
  else if(raw.startsWith('#')){
   let h=raw.slice(1);if(h.length===3||h.length===4)h=[...h].map(x=>x+x).join('')
   if(![6,8].includes(h.length))return raw
   rgb=[0,2,4].map(i=>parseInt(h.slice(i,i+2),16));if(h.length===8)alpha=parseInt(h.slice(6),16)/255
  } else {const numbers=raw.match(/[\d.]+/g)?.map(Number);if(!numbers||numbers.length<3||raw.includes('%'))return raw;rgb=numbers.slice(0,3);alpha=numbers[3]??1}
  const [r,g,b]=rgb.map(n=>n/255) as [number,number,number],max=Math.max(r,g,b),min=Math.min(r,g,b),l=(max+min)/2,d=max-min
  const s=d===0?0:d/(1-Math.abs(2*l-1));let h=d===0?215:max===r?60*(((g-b)/d)%6):max===g?60*((b-r)/d+2):60*((r-g)/d+4);if(h<0)h+=360
  if(alpha<.45)return raw
  let target:number,sat:number
  if(role==='surface'){if(l<.82)return raw;target=.105+(l-.82)/.18*.045;sat=d<.035?.34:Math.min(s,.3)}
  else if(role==='line'){if(l<.6)return raw;target=.24;sat=.24}
  else {if(l>.67)return raw;target=l<.32?.88:.75;sat=d<.08?.3:Math.min(s,.72)}
  return `hsl(${Math.round(d<.035?215:h)} ${Math.round(sat*100)}% ${Math.round(target*100)}%${alpha<1?' / '+alpha.toFixed(3):''})`
 })
}
function role(d:Declaration):'surface'|'text'|'line'|undefined{
 if(d.prop.startsWith('--'))return undefined
 if(/^(background|background-color|background-image)$/.test(d.prop))return 'surface'
 if(/^(color|caret-color|text-decoration-color|fill)$/.test(d.prop))return 'text'
 if(/^(border|outline)(-|$)/.test(d.prop)||d.prop==='stroke')return 'line'
}
export function enterprisePalette():Plugin{return {
 postcssPlugin:'xhc-enterprise-palette',OnceExit(root){
  const originals:Rule[]=[];root.walkRules(r=>{originals.push(r)})
  for(const r of originals){
   const source=(r.source?.input.file||'').replaceAll('\\','/')
   if(source.includes('/node_modules/')||source.includes('/theme/dark.css')||source.includes('/Logo.vue')||source.includes('/BrandBadge.vue')||r.selector.includes('data-theme')||r.selector.includes('html.dark'))continue
   let excluded=false;for(let p:Rule['parent']|import('postcss').Document=r.parent;p;p=p.parent){if(p.type==='atrule'&&(/keyframes/i.test(p.name)||p.name==='media'&&/print/.test(p.params)))excluded=true}if(excluded)continue
   const clone=r.clone({nodes:[]})
   for(const node of r.nodes||[]){if(node.type!=='decl')continue;const kind=role(node);if(!kind)continue;const value=colour(node.value,kind);if(value!==node.value)clone.append(node.clone({value}))}
   if(!clone.nodes?.length)continue
   clone.selectors=r.selectors.map(s=>/^(:root|html)(?=[\s.:#\[]|$)/.test(s)?s.replace(/^(:root|html)/,'html[data-theme="dark"]'):`html[data-theme="dark"] ${s}`)
   const media={name:'media',params:'screen',nodes:[clone]};r.after(media)
  }
 }
}}

// This runs before the application/CSS load, preventing a light first frame.
export function themeBootstrap(){return {name:'xhc-theme-bootstrap',transformIndexHtml(){return [{tag:'script',injectTo:'head-prepend' as const,children:"try{var t=document.cookie.split('; ').find(function(x){return x.indexOf('xhc_theme=')===0});t=t?t.slice(10):localStorage.getItem('xhc_theme');t=t==='dark'?'dark':'light';document.documentElement.dataset.theme=t;document.documentElement.classList.toggle('dark',t==='dark');document.documentElement.style.colorScheme=t}catch(e){}"}]}}}
