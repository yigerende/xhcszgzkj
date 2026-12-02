const $=selector=>document.querySelector(selector);
const {apps,articles}=JSON.parse($('#records').textContent);
const byName=new Map(apps.map(a=>[a.name,a]));
const colors=['#2678db','#169e88','#7d67d7','#2c91bd','#d68d29','#2678db','#2678db','#2678db'];
const docTitle=Object.keys(articles).find(n=>n.includes('PD20W'));
const recentKey='xhc-preview-ice-recents';
const thumbs={'产品选型':'芯华超官网/charger.webp','资料中心':'芯华超方案展厅/circuit-macro.webp','样品服务':'芯华超方案展厅/open.webp','研发中心':'芯华超官网/bench.webp'};
const seed=['产品选型','资料中心','样品服务','研发中心'];
let recent=seed.slice();
try{const saved=JSON.parse(localStorage.getItem(recentKey));if(Array.isArray(saved))recent=[...new Set(saved.filter(n=>byName.has(n)))].slice(0,10)}catch{}
function action(title,callback){
  const button=document.createElement('button');button.type='button';button.textContent=title;button.onclick=callback;return button;
}
function remember(name){
  recent=[name,...recent.filter(n=>n!==name)].slice(0,10);
  try{localStorage.setItem(recentKey,JSON.stringify(recent))}catch{}
  drawRecent();
}
function drawRecent(){
  const root=$('#recent');root.replaceChildren();
  for(const name of recent.slice(0,4)){
    const a=byName.get(name),button=action('',()=>openApp(name));button.className='recent-row';
    const image=document.createElement('img');image.src='../'+(thumbs[name]||'芯华超官网/pcb.webp');image.alt='';
    const label=document.createElement('b');label.textContent=name;
    const hint=document.createElement('small');hint.textContent=a.hint;
    button.append(image,label,hint);root.append(button);
  }
}
const modal=$('#space-modal'),body=$('#modal-content');
function start(title){modal.querySelector('h2').textContent=title;body.replaceChildren();if(!modal.open)modal.showModal()}
function openApp(name){
  const a=byName.get(name);start(name);
  const description=document.createElement('p');description.textContent=a.hint;
  const link=document.createElement('a');link.href=a.href;link.target='_blank';link.rel='noopener';link.textContent='进入'+name+' →';link.onclick=()=>remember(name);body.append(description,link);
}
function showArticle(name){
  start(name);
  for(const line of articles[name]){const paragraph=document.createElement('p');paragraph.textContent=line.text;body.append(paragraph)}
}
const openName=name=>byName.has(name)?openApp(name):showArticle(name);
function listing(title,names){start(title);for(const n of names)body.append(action(n,()=>openName(n)))}
function search(){
  start('搜索业务与工作入口');
  const field=document.createElement('input');field.type='search';field.setAttribute('aria-label','搜索关键词');field.placeholder='输入业务、入口或资料名称';
  const results=document.createElement('div');body.append(field,results);
  function filter(){
    const q=field.value.trim().toLowerCase();
    results.replaceChildren();
    for(const n of [...byName.keys(),...Object.keys(articles)].filter(n=>(n+(byName.get(n)?.hint||'')).toLowerCase().includes(q)))results.append(action(n,()=>openName(n)));
    if(!results.childElementCount)results.textContent='没有找到匹配的内容。';
  }
  field.oninput=filter;filter();field.focus();
}
function menu(title,links){
  start(title);
  for(const item of links){const link=document.createElement('a');link.href=item.href;link.target='_blank';link.rel='noopener';link.textContent=item.title;body.append(link)}
}
const modules=[...new Map([...document.querySelectorAll('.topbar a[href]')].filter(a=>a.href.includes('5173/')&&a.textContent.trim()).map(a=>[a.href,{title:a.textContent.trim(),href:a.href}])).values()];
const popular=[...apps.slice(0,6),byName.get('样品服务'),byName.get('资料中心')];
for(const [i,a] of popular.entries()){
  const tile=action('',()=>openApp(a.name));tile.className='app-link';tile.style.setProperty('--tone',colors[i]);
  tile.innerHTML='<span class="app-stamp">'+a.icon+'</span><span><b>'+a.name+'</b><small>'+a.hint+'</small></span><span class="cue" aria-hidden="true">›</span>';
  $('#apps').append(tile);
}
['产品选型','样品服务','技术支持'].forEach(name=>$('#hero-links').append(action(name,()=>openApp(name))));
drawRecent();
$('[data-list="全部应用"]').onclick=()=>listing('全部应用',[...byName.keys()]);
$('[data-list="最近使用"]').onclick=()=>listing('最近使用',recent);
$('#read').onclick=()=>showArticle(docTitle);
$('.global-search-trigger').onclick=search;
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();search()}});
$('.theme-toggle').onclick=()=>{const html=document.documentElement;html.dataset.theme=html.dataset.theme==='dark'?'light':'dark';html.style.colorScheme=html.dataset.theme};
$('.notification-button').onclick=()=>listing('通知公告',Object.keys(articles).filter(n=>n!==docTitle));
$('.header-shortcuts-trigger').onclick=()=>listing('快捷入口',[...byName.keys()]);
$('.top-more').onclick=()=>menu('更多应用',modules);
$('.top-choice').onclick=()=>menu('岗位门户',modules.filter(item=>item.href.includes('/portals/')));
$('.ep-account').onclick=()=>menu('平台管理员',[{title:'打开员工工作空间',href:'http://127.0.0.1:5173/'}]);
modal.querySelector('header button').onclick=()=>modal.close();

const crystalHero = $('.ice-hero');
let crystalVisible = true;
function updateCrystalMotion(){
  crystalHero.toggleAttribute('data-still', document.hidden || !crystalVisible || modal.open);
}
new IntersectionObserver(([entry]) => {
  crystalVisible = entry.isIntersecting;
  updateCrystalMotion();
}).observe(crystalHero);
document.addEventListener('visibilitychange',updateCrystalMotion);
modal.addEventListener('toggle',updateCrystalMotion);
