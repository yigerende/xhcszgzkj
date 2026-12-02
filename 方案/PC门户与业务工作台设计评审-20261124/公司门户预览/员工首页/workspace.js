const $ = selector => document.querySelector(selector);
const hero=$('.campus-hero'), markers=[...hero.querySelectorAll('.carousel-triangles button')];
const slides=JSON.parse($('#slides').textContent), peek=$('#peek');
const reduce=matchMedia('(prefers-reduced-motion:reduce)');
let current=2, timer;
const animatedCampus = document.body.classList.contains('campus-motion');
let heroVisible = true;
let outgoingAnimation;

function rotate(i){
  current=(i+slides.length)%slides.length;
  const slide=slides[current];
  hero.className=slide.cls;
  outgoingAnimation?.cancel();
  const previous = hero.querySelector('.company-slide');
  if (animatedCampus && !reduce.matches && heroVisible) {
    previous.insertAdjacentHTML('beforebegin', slide.html);
    previous.inert = true;
    previous.setAttribute('aria-hidden','true');
    const animation = previous.animate([{opacity:1},{opacity:0}], {duration:320,easing:'ease-out',fill:'both'});
    outgoingAnimation = animation;
    const cleanup = () => {
      previous.remove();
      if (outgoingAnimation === animation) outgoingAnimation = undefined;
    };
    animation.onfinish = cleanup;
    animation.oncancel = cleanup;
  } else {
    previous.outerHTML = slide.html;
  }
  markers.forEach((m,n)=>{m.classList.toggle('active',current===n);m.setAttribute('aria-current',String(n===current))});
}
function schedule(){
  clearTimeout(timer);
  const paused = reduce.matches || document.hidden || !heroVisible || peek.open || hero.matches(':hover,:focus-within');
  if (animatedCampus) hero.dataset.motionPaused = String(paused);
  if (paused) return;
  timer=setTimeout(()=>{rotate(current+1);schedule()},9000);
}
markers.forEach((m,i)=>m.onclick=()=>rotate(i));
$('.carousel-next').onclick=()=>rotate(current+1);
$('.carousel-previous').onclick=()=>rotate(current-1);
hero.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();rotate(current+(e.key==='ArrowLeft'?-1:1))}};
let touchX;hero.addEventListener('touchstart',e=>touchX=e.touches[0].clientX,{passive:true});
hero.addEventListener('touchend',e=>{const delta=e.changedTouches[0].clientX-touchX;if(Math.abs(delta)>55)rotate(current+(delta<0?1:-1))},{passive:true});
['mouseenter','mouseleave','focusin','focusout'].forEach(n=>hero.addEventListener(n,()=>requestAnimationFrame(schedule)));
document.addEventListener('visibilitychange',schedule);reduce.addEventListener('change',schedule);peek.addEventListener('close',schedule);
const cards=[...document.querySelectorAll('.pw-row')].map(row=>({row,title:row.querySelector('b').textContent,meta:row.querySelector('small').textContent,href:row.closest('section').querySelector('header a').href}));
const entries=[...document.querySelectorAll('.campus-entry-list a')].map(a=>({title:a.querySelector('b').textContent,meta:a.querySelector('small').textContent,href:a.href}));
function details(title,items){
  const body=peek.querySelector('div');body.replaceChildren();peek.querySelector('h2').textContent=title;
  for(const item of items){
    const link=document.createElement('a');link.textContent=item.title;link.href=item.href;link.target='_blank';link.rel='noopener';body.append(link);
    if(item.meta){const info=document.createElement('p');info.textContent=item.meta;body.append(info)}
  }
  if(!items.length)body.textContent='没有找到匹配的内容。';
  if(!peek.open)peek.showModal();
}
cards.forEach(item=>item.row.onclick=()=>details(item.title,[{...item,title:'进入业务页面 →'}]));
function openSearch(){
  details('搜索业务与工作入口',[]);
  const body=peek.querySelector('div');
  const field=document.createElement('input');
  field.type='search';field.placeholder='输入业务、入口或资料名称';field.setAttribute('aria-label','搜索关键词');
  const results=document.createElement('div');body.replaceChildren(field,results);
  const catalog=[...entries,...cards,...modules];
  function filter(){
    const term=field.value.trim().toLowerCase();
    results.replaceChildren();
    for(const item of catalog.filter(x=>(x.title+(x.meta||'')).toLowerCase().includes(term))){
      const a=document.createElement('a');a.href=item.href;a.rel='noopener';a.target='_blank';a.textContent=item.title;results.append(a);
    }
    if(!results.childElementCount)results.textContent='没有找到匹配的内容。';
  }
  field.oninput=filter;filter();field.focus();
}
$('.global-search-trigger').onclick=openSearch;
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();openSearch()}});
const nav=[...document.querySelectorAll('.topbar a[href]')].filter(a=>a.textContent.trim() && a.href.includes('5173/'));
const modules=[...new Map(nav.map(a=>[a.textContent.trim(),{title:a.textContent.trim(),href:a.href}])).values()];
for(const [sel,label,items] of [['.top-more','更多应用',modules],['.top-choice','岗位门户',modules.filter(a=>a.href.includes('/portals/'))],['.header-shortcuts-trigger','快捷入口',entries],['.notification-button','通知公告',cards.slice(0,3)],['.ep-account','平台管理员',[{title:'打开员工工作空间',href:'http://127.0.0.1:5173/'}]]]){
  const b=$(sel);if(b)b.onclick=()=>details(label,items);
}
$('.theme-toggle').onclick=()=>{const doc=document.documentElement;doc.dataset.theme=doc.dataset.theme==='dark'?'light':'dark';doc.style.colorScheme=doc.dataset.theme};
hero.addEventListener('click',e=>{if(e.target.closest('.company-slide-copy button,.company-slide-copy a')){e.preventDefault();const article=cards.find(item=>item.title.includes('PD20W'));if(article)article.row.click()}});
if (animatedCampus) {
  new IntersectionObserver(([entry]) => {
    heroVisible = entry.isIntersecting;
    schedule();
  }).observe(hero);
  peek.addEventListener('toggle', schedule);
  reduce.addEventListener('change', () => {
    if (reduce.matches) outgoingAnimation?.cancel();
  });
}
peek.querySelector('button').onclick=()=>peek.close();schedule();
