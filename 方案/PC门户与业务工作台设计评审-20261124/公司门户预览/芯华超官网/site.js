'use strict';
const $=selector=>document.querySelector(selector);
const hero=$('.hero'), mast=$('.mast'), slides=Array.from(hero.querySelectorAll('.slide'));
const indicators=Array.from(hero.querySelectorAll('.indicators button'));
const motion=matchMedia('(prefers-reduced-motion: reduce)');
const panel=$('#panel'), body=$('#panel-body');
let slideIndex=0,timer,inside=false,touchX;
function schedule(){
 clearTimeout(timer);
 if(!motion.matches&&!document.hidden&&!panel.open&&!inside&&!hero.matches(':focus-within')&&scrollY<hero.offsetHeight)timer=setTimeout(()=>show(slideIndex+1),7800);
}
function show(index){
 slideIndex=(index+slides.length)%slides.length;
 slides.forEach((slide,i)=>{
  slide.classList.toggle('active',i===slideIndex);slide.inert=i!==slideIndex;
  if(i===slideIndex)indicators[i].setAttribute('aria-current','true');else indicators[i].removeAttribute('aria-current');
 });
 const dark=slides[slideIndex].dataset.theme==='dark';
 mast.classList.toggle('on-dark',dark);hero.classList.toggle('on-dark',dark);schedule();
}
$('.prev').onclick=()=>show(slideIndex-1);$('.next').onclick=()=>show(slideIndex+1);
indicators.forEach((b,i)=>b.onclick=()=>show(i));
hero.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse'){inside=true;schedule()}});
hero.addEventListener('pointerleave',()=>{inside=false;schedule()});
hero.addEventListener('focusin',schedule);hero.addEventListener('focusout',()=>setTimeout(schedule));
hero.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(slideIndex+(e.key==='ArrowLeft'?-1:1))}});
hero.addEventListener('touchstart',e=>touchX=e.changedTouches[0].clientX,{passive:true});
hero.addEventListener('touchend',e=>{const dx=e.changedTouches[0].clientX-touchX;if(Math.abs(dx)>65)show(slideIndex+(dx<0?1:-1))},{passive:true});
document.addEventListener('visibilitychange',schedule);motion.addEventListener('change',schedule);
const catalog=[
 {name:'20 W',caption:'便携快充方案',image:'charger.webp',desc:'面向手机等便携设备的充电设计。选型时从充电接口、协议需求与适配器体积入手。'},
 {name:'30 W',caption:'电源适配方案',image:'pcb.webp',desc:'围绕 30 W 输出需求选择电源与协议方案，设计阶段一起评估板型、接口和温升。'},
 {name:'65 W',caption:'高功率快充方案',image:'../power-design.webp',desc:'面向较高功率的 USB-C 充电应用，重点关注功率级、散热空间与负载兼容性。'},
 {name:'USB PD',caption:'协议与应用验证',image:'bench.webp',desc:'结合电源方案检查充电端与受电端的协议协商、功率切换和实际负载表现。'},
 {name:'选型支持',desc:'明确设备类型、目标功率、接口数量和结构尺寸，按产品需求选择方案。'},
 {name:'样品验证',desc:'使用方案板和目标设备验证协议握手、满载温升及异常保护，记录样品版本与测试条件。'},
 {name:'设计资料',desc:'方案设计常用资料包括芯片规格书、参考原理图、物料清单和 PCB 布局要点。'}
];
function contents(title){
 $('#panel-title').textContent=title;body.replaceChildren();if(!panel.open)panel.showModal();schedule();
}
function details(item){
 contents(item.name+(item.caption?' · '+item.caption:''));
 if(item.image){const img=new Image();img.className='panel-image';img.alt='';img.src=item.image;body.append(img)}
 const p=document.createElement('p');p.textContent=item.desc;body.append(p);
}
const deck=$('#product-deck');
catalog.slice(0,4).forEach((item,i)=>{
 const button=document.createElement('button');button.type='button';button.className='product'+(i?'':' is-expanded');
 button.innerHTML='<img alt="" loading="lazy"><span class="shadow"></span><span class="text"><strong></strong><small></small></span><span class="more" aria-hidden="true">↗</span>';
 button.querySelector('img').src=item.image;button.querySelector('strong').textContent=item.name;button.querySelector('small').textContent=item.caption;
 const expand=()=>Array.from(deck.children).forEach(b=>b.classList.toggle('is-expanded',b===button));
 button.onpointerenter=expand;button.onfocus=expand;button.onclick=()=>details(item);deck.append(button);
});
document.querySelectorAll('[data-detail]').forEach(b=>b.onclick=()=>details(catalog.find(x=>x.name===b.dataset.detail)));
$('#open-search').onclick=()=>{
 contents('搜索方案与支持');const input=document.createElement('input');input.type='search';input.placeholder='输入功率、协议或技术服务';input.setAttribute('aria-label','搜索关键词');
 const results=document.createElement('ul');
 const render=()=>{
  const normalize=s=>s.toLowerCase().replace(/\s+/g,'');const term=normalize(input.value);
  const matches=catalog.filter(x=>normalize([x.name,x.caption||'',x.desc].join(' ')).includes(term));results.replaceChildren();
  for(const item of matches){const li=document.createElement('li'),b=document.createElement('button');b.textContent=[item.name,item.caption].filter(Boolean).join(' · ');b.onclick=()=>details(item);li.append(b);results.append(li)}
  if(!matches.length){const li=document.createElement('li');li.textContent='没有匹配的方案或服务';results.append(li)}
 };
 input.addEventListener('input',render);body.append(input,results);render();input.focus();
};
$('#close-panel').onclick=()=>panel.close();
panel.addEventListener('click',e=>{if(e.target===panel){const rect=panel.getBoundingClientRect();if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)panel.close()}});
panel.addEventListener('close',schedule);
const toggle=$('#menu-toggle');
function menu(open){mast.classList.toggle('menu-open',open);toggle.setAttribute('aria-expanded',String(open));toggle.setAttribute('aria-label',open?'收起导航':'打开导航')}
toggle.onclick=()=>menu(!mast.classList.contains('menu-open'));mast.querySelector('nav').addEventListener('click',()=>menu(false));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&mast.classList.contains('menu-open')){menu(false);toggle.focus()}});
const navLinks=Array.from(document.querySelectorAll('#main-nav a'));
let frame=0,heroInView=true;
function updateNav(){
 frame=0;mast.classList.toggle('scrolled',scrollY>25);
 const anchor=navLinks.filter(a=>$(a.hash).getBoundingClientRect().top<innerHeight*.4).at(-1)||navLinks[0];
 navLinks.forEach(a=>{if(a===anchor)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current')});
 const visible=scrollY<hero.offsetHeight;if(visible!==heroInView){heroInView=visible;schedule()}
}
window.addEventListener('scroll',()=>{if(!frame)frame=requestAnimationFrame(updateNav)},{passive:true});show(0);updateNav();
