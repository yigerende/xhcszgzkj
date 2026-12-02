const $ = s => document.querySelector(s);
const glyph = name => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+ICONS[name]+'</svg>';
const entry = (title,body=title,cls='') => '<button type="button" class="'+cls+'" data-entry="'+title+'">'+body+'</button>';
const centers = [
 ['研发中心','芯片验证与评审','chip','#2774dc'],['客户中心','客户与样品跟进','customer','#159b88'],['采购中心','到料与交付协同','package','#7962ce'],
 ['品质中心','验证与质量标准','shield','#2e8bc3'],['知识中心','产品手册与规范','bookOpen','#e49121'],['员工服务','办公与人事服务','users','#326fde']
];
const bulletins=[
 ['年度质量内审资料提交安排','11-25','品质部','本周五前，各部门整理质量记录、检验报告与整改跟踪表，提交部门负责人复核。'],
 ['十二月培训课程开放报名','11-24','人事部','本期开放电源管理芯片基础、ESD 操作与样品交付三门课程。'],
 ['新产品样品领用规范更新','11-23','研发部','领取工程样品时请填写用途、批次和预计归还日期，以便追踪验证记录。'],
 ['研发实验室设备校准安排','11-21','实验室','周五下午分批校准示波器及可编程电源，已预订时段可联系设备管理员调整。'],
 ['月末供应商对账资料清单','11-20','采购部','本月对账需核对采购单、签收入库记录和异常差异。']
];
const progress=[
 ['功率器件可靠性验证进入复测','11-25','器件研发组','已完成高温老化测试，本周复核温升曲线，周五输出验证结论。'],
 ['车载电源参考设计完成评审','11-24','应用工程组','样机通过内部评审，已更新效率曲线、关键波形及推荐物料表。'],
 ['华东客户送样完成首批签收','11-23','客户服务组','首批工程样品已签收，应用工程师将跟进上板验证。'],
 ['新批次晶圆完成来料抽检','11-22','品质部','本批次外观与尺寸抽检记录已归档，待排程上线。'],
 ['产品选型手册更新至十一月版','11-20','产品部','本次更新补充转换效率、推荐应用与封装尺寸索引。']
];
const resources=[
 ['产品选型','产品系列、参数与应用','search','查询产品',['电源管理芯片选型表','功率器件封装对照表']],
 ['样品服务','样品申请与验证跟踪','flow','查看样品',['工程样品领用流程','样品验证记录']],
 ['技术支持','参考设计与技术问题','mail','进入支持',['车载电源参考设计完成评审','实验室预约指引']],
 ['资料中心','手册、规范与表单','folder','浏览资料',['产品选型手册更新至十一月版','ESD 防护操作规范']]
];
const metrics=[
 ['在研项目','28','项','较上月增加 3 项','chip','在研设计 16 项，应用验证 8 项，量产导入 4 项。'],
 ['本月送样','136','批','本周新增 18 批','package','客户验证 102 批，方案评估 34 批。'],
 ['产品资料','864','份','本月更新 26 份','bookOpen','选型资料 320 份、应用笔记 286 份、测试与规范 258 份。'],
 ['交付准时率','97.6','%','较上月提升 1.2 个百分点','target','本月到期交付 125 批，其中按期完成 122 批。']
];
const details = new Map([...bulletins,...progress].map(([title,date,owner,desc])=>[title,[owner+' · 2026-'+date,desc]]));
for(const [title,,unit,,icon,desc] of metrics) details.set(title,['11 月运营数据 · 示例',desc]);
Object.entries({
 '电源管理芯片选型表':'按输入电压、负载电流及封装对照各系列的适用范围。','功率器件封装对照表':'对照封装尺寸、引脚排列和散热要求。','工程样品领用流程':'依次确认型号、填写样品数量、提交用途并登记签收。','样品验证记录':'本周跟进三批验证样品，分别处于上板测试、波形复核和报告整理阶段。',
 '实验室预约指引':'先选择仪器与时段，再确认测试项目、负责人和预计使用时长。','ESD 防护操作规范':'作业前确认接地与腕带，领料、转运及归库均使用防静电包装。',
 '员工培训日历':'本周五安排电源管理基础课程，下一场为十二月 ESD 防护培训。','采购到料跟踪':'本周四跟进封装到料，周五复核交付差异及补料安排。'
}).forEach(([title,desc])=>details.set(title,['业务资料 · 示例',desc]));
const groups = new Map([
 ['通知公告',bulletins.map(r=>r[0])],['业务动态',progress.map(r=>r[0])],['研发中心',[progress[0][0],progress[1][0],'样品验证记录']],
 ['客户中心',[progress[2][0],'工程样品领用流程']],['采购中心',['采购到料跟踪',bulletins[4][0]]],['品质中心',[bulletins[0][0],progress[3][0],'ESD 防护操作规范']],
 ['知识中心',['电源管理芯片选型表','功率器件封装对照表','ESD 防护操作规范']],['员工服务',['员工培训日历','实验室预约指引',bulletins[1][0]]],
 ...resources.map(([t,a,b,c,items])=>[t,items])
]);
$('.top nav').innerHTML=['首页','研发中心','客户中心','采购中心','品质中心','知识中心','业务动态'].map(n=>entry(n)).join('');
$('.entries').innerHTML=centers.map(([n,sub,ic,tone])=>entry(n,'<i class="entry-icon" style="--tone:'+tone+'">'+glyph(ic)+'</i><span><b>'+n+'</b><small>'+sub+'</small></span><span class="chev">›</span>')).join('');
function listPanel(id,name,ic,items){$(id).innerHTML='<header><h2>'+glyph(ic)+name+'</h2>'+entry(name,'更多 ›')+'</header>'+items.map(([n,d])=>entry(n,'<span>'+n+'</span><time>'+d+'</time>','line-item')).join('')}
listPanel('#notices','通知公告','megaphone',bulletins);listPanel('#updates','业务动态','file',progress);
$('#numbers').innerHTML='<header><h2>'+glyph('chart')+'运营数据</h2><small>2026 年 11 月 · 示例</small></header><div class="stats">'+metrics.map(([n,v,u,change,ic])=>entry(n,'<span>'+n+'</span><strong>'+v+'<sup style="font-size:11px">'+u+'</sup></strong><small>'+change+'</small>'+glyph(ic))).join('')+'</div>';
$('.services').innerHTML=resources.map(([n,sub,ic,action])=>entry(n,'<strong>'+n+'</strong><small>'+sub+'</small><span class="action">'+action+' ›</span><i class="service-art">'+glyph(ic)+'</i>')).join('');
const slides=[['快充电源<br>方案设计','20 W　 /　 30 W　 /　 65 W'],['从<em>实验验证</em><br>到可靠交付','器件验证　/　应用测试　/　质量追溯'],['每一颗<em>芯片</em><br>都有适合的应用','电源管理　/　产品选型　/　参考设计']];
const hero=$('.hero'),dialog=$('dialog'),motion=matchMedia('(prefers-reduced-motion: reduce)');let slide=0,timer;
$('.indicators').innerHTML=slides.map((_,i)=>'<button data-slide="'+i+'" aria-label="第 '+(i+1)+' 张"></button>').join('');
function showSlide(index){slide=(index+slides.length)%slides.length;hero.dataset.slide=String(slide);$('.headline h1').innerHTML=slides[slide][0];$('.headline p').textContent=slides[slide][1];document.querySelectorAll('.indicators button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===slide)))}
function schedule(){clearTimeout(timer);if(!motion.matches&&!document.hidden&&!dialog.open&&!hero.matches(':hover,:focus-within'))timer=setTimeout(()=>{showSlide(slide+1);schedule()},9500)}
function go(index){showSlide(index);schedule()}
hero.addEventListener('pointerenter',()=>clearTimeout(timer));hero.addEventListener('pointerleave',schedule);hero.addEventListener('focusin',()=>clearTimeout(timer));hero.addEventListener('focusout',()=>setTimeout(schedule,0));motion.addEventListener('change',schedule);document.addEventListener('visibilitychange',schedule);dialog.addEventListener('close',schedule);
hero.addEventListener('keydown',e=>{
 if(e.target instanceof HTMLInputElement||!['ArrowLeft','ArrowRight'].includes(e.key))return;
 e.preventDefault();go(slide+(e.key==='ArrowLeft'?-1:1));
});
$('.prev').onclick=()=>go(slide-1);$('.next').onclick=()=>go(slide+1);$('.hot').innerHTML='<b>常用搜索</b>'+['样品','选型','培训'].map(n=>'<button data-query="'+n+'">'+n+'</button>').join('');
function show(title,items,description){$('#dialog-title').textContent=title;const body=$('dialog .body');body.replaceChildren();
 if(items){if(items.length)body.innerHTML=items.map(n=>entry(n)).join('');else body.textContent='没有找到相关内容，试试产品型号、部门或服务名称。'}
 else {const [meta,content]=description;const source=document.createElement('small'),text=document.createElement('p');source.textContent=meta;text.textContent=content;body.append(source,text)}
 if(!dialog.open)dialog.showModal();clearTimeout(timer)
}
function search(term){const query=term.trim().toLowerCase();const titles=[...groups.keys(),...details.keys()];show(query?'搜索「'+term.trim()+'」':'全部服务',titles.filter(n=>(n+' '+(details.get(n)||[]).join(' ')).toLowerCase().includes(query)))}
$('.finder form').onsubmit=e=>{e.preventDefault();search($('.finder input').value)};
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
 if(b.matches('dialog header button'))return dialog.close();if(b.dataset.slide!==undefined)return go(+b.dataset.slide);
 if(b.dataset.query){$('.finder input').value=b.dataset.query;return search(b.dataset.query)}
 const n=b.dataset.entry;if(n==='首页')return window.scrollTo({top:0});if(groups.has(n))show(n,groups.get(n));else if(details.has(n))show(n,null,details.get(n));
});
showSlide(0);schedule();