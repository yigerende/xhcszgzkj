'use strict';
const $=selector=>document.querySelector(selector);
const scenes=[
 {title:'快充电源方案',topic:'USB Power Delivery',lead:'为手机、平板与笔记本设计 USB-C 电源。',image:'circuit-macro.webp'},
 {title:'样品验证',topic:'Sample validation',lead:'连接实际受电设备，检查充电协议与负载响应。',line:'记录样品版本、测试条件和温升表现。',image:'../芯华超官网/bench.webp'},
 {title:'设计评审',topic:'Design review',lead:'从器件选型到板上布局，逐项评审设计输入。',line:'结合外壳空间与接口位置，安排电源回路。',image:'../芯华超官网/engineers.webp'}
];
const powers={
 20:{name:'便携快充',image:'mobile.webp',intro:'面向手机和随身设备，先确定接口和协议需求，再安排电源板的安装空间。',checks:['确认设备支持的 USB-C 充电档位','核对板型尺寸和接口位置','使用目标设备完成兼容性验证']},
 30:{name:'紧凑适配器',image:'tablet.webp',intro:'围绕持续输出与适配器体积选择器件，并按实际负载检查整机热量分布。',checks:['明确目标负载与输出档位','对照外壳检查器件高度','测量持续充电时的温升']},
 65:{name:'高功率适配器',image:'notebook.webp',intro:'面向具备相应 USB-C 供电能力的设备，重点评估功率回路、线缆和散热条件。',checks:['匹配受电设备与线缆能力','评审功率级及散热路径','记录峰值和持续负载测试结果']}
};
const sheet=$('#sheet'),photo=$('.sheet-photo'),sheetBody=$('#sheet-body'),action=$('#sheet-action');
let watts=null;
const element=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
function openSheet(title,image){
 $('#sheet-title').textContent=title;photo.hidden=!image;
 if(image)photo.querySelector('img').src=image;
 sheetBody.replaceChildren();if(!sheet.open)sheet.showModal();
}
function openPower(value){
 watts=value;const choice=powers[watts];openSheet(watts+' W · '+choice.name,choice.image);
 const list=document.createElement('ul');list.append(...choice.checks.map(line=>element('li',line)));
 sheetBody.append(element('p',choice.intro),element('h3','设计与验证重点'),list);
 action.textContent='查看 '+watts+' W 选型清单';action.onclick=()=>openKit(watts);
}
function openKit(value){
 const title=(value?value+' W ':'快充方案')+'选型清单';
 openSheet(title,null);
 const rows=[['受电设备','设备型号、充电接口、配套线缆。'],['输出需求','目标功率、协议档位、典型和最大负载。'],['结构条件','外壳尺寸、接口位置、电源板安装与散热空间。']];
 if(value)rows.push(['验证重点',powers[value].checks.join('；')+'。']);
 const list=document.createElement('dl');
 rows.forEach(([term,desc])=>list.append(element('dt',term),element('dd',desc)));sheetBody.append(list);
 action.textContent='下载清单 ↓';action.onclick=()=>{
  const text=['芯华超科技 · '+title,'',...rows.flatMap(([term,desc])=>[term,desc,'项目记录：',''])].join('\r\n');
  const url=URL.createObjectURL(new Blob(['\uFEFF',text],{type:'text/plain;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download='芯华超-'+title+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
}
document.querySelectorAll('[data-power]').forEach(b=>b.onclick=()=>openPower(b.dataset.power));
document.querySelectorAll('[data-kit]').forEach(b=>b.onclick=()=>openKit(null));
$('.close').onclick=()=>sheet.close();
sheet.addEventListener('click',e=>{const r=sheet.getBoundingClientRect();if(e.target===sheet&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))sheet.close()});
const stages=Array.from(document.querySelectorAll('.scene')),dots=Array.from(document.querySelectorAll('.page-controls button')),hero=$('.hero');
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let current=0,timer,hover=false,inView=true;
function schedule(){
 clearTimeout(timer);
 if(inView&&!hover&&!document.hidden&&!reduced.matches&&!hero.matches(':focus-within')&&!sheet.open)timer=setTimeout(()=>{if(!reduced.matches&&!sheet.open&&!document.hidden)showScene(current+1)},10000);
}
function showScene(index){
 current=(index+scenes.length)%scenes.length;const slide=scenes[current],next=scenes[(current+1)%scenes.length];
 stages.forEach((node,i)=>node.classList.toggle('current',i===current));
 dots.forEach((b,i)=>{if(i===current)b.setAttribute('aria-current','true');else b.removeAttribute('aria-current')});
 $('#topic').textContent=slide.topic;$('#headline').textContent=slide.title;$('#lead').textContent=slide.lead;
 if(slide.line)$('#lead').append(document.createElement('br'),slide.line);
 $('.watt-links').hidden=current!==0;$('.scene-link').hidden=current===0;
 $('.next-scene img').src=next.image;$('.next-scene b').textContent=next.title;$('.next-scene').setAttribute('aria-label','下一幅：'+next.title);schedule();
}
$('.previous').onclick=()=>showScene(current-1);
$('.next').onclick=()=>showScene(current+1);
dots.forEach((b,i)=>b.onclick=()=>showScene(i));$('.next-scene').onclick=()=>showScene(current+1);
hero.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();showScene(current+(e.key==='ArrowLeft'?-1:1))}});
hero.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse'){hover=true;schedule()}});
hero.addEventListener('pointerleave',()=>{hover=false;schedule()});
hero.addEventListener('focusin',schedule);hero.addEventListener('focusout',()=>setTimeout(schedule));sheet.addEventListener('close',schedule);
document.addEventListener('visibilitychange',schedule);reduced.addEventListener('change',schedule);
new IntersectionObserver(entries=>{inView=entries[0].isIntersecting;schedule()}).observe(hero);
let touch;
hero.addEventListener('touchstart',e=>{const t=e.changedTouches[0];touch=[t.clientX,t.clientY]},{passive:true});
hero.addEventListener('touchend',e=>{if(!touch)return;const t=e.changedTouches[0],dx=t.clientX-touch[0],dy=t.clientY-touch[1];touch=null;if(Math.abs(dx)>55&&Math.abs(dx)>Math.abs(dy)*1.4)showScene(current+(dx<0?1:-1))},{passive:true});
hero.addEventListener('touchcancel',()=>touch=null);
const menu=$('#nav'),burger=$('.burger');
function openMenu(open){menu.classList.toggle('show',open);burger.setAttribute('aria-expanded',String(open));burger.setAttribute('aria-label',open?'收起导航':'展开导航')}
burger.onclick=()=>openMenu(!menu.classList.contains('show'));
document.addEventListener('click',e=>{if(!burger.contains(e.target))openMenu(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.classList.contains('show')){openMenu(false);burger.focus()}});
const steps=Array.from(document.querySelectorAll('.steps details'));
steps.forEach((step,i)=>step.addEventListener('toggle',()=>{
 if(!step.open)return;
 steps.filter(other=>other!==step).forEach(other=>other.open=false);
 const processPhoto=$('#process-photo');processPhoto.src=[scenes[2].image,scenes[0].image,scenes[1].image][i];
 processPhoto.alt=step.querySelector('summary').textContent+'场景';
}));
showScene(0);
