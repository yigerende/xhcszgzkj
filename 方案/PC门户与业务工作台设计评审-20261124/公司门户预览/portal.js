const variant=new URLSearchParams(location.search).get('v')==='F'?'F':'E'
document.body.classList.add('version-'+variant.toLowerCase())
const shortcuts=[
 ['发起流程','flow','#2e9af4'],['合同审批','shield','#33b69a'],['费用报销','wallet','#9371df'],['出差申请','briefcase','#f4a148'],['会议预订','calendar','#28acd0'],['工作台账','ledger','#4d8cf3'],['请假申请','form','#f0757c'],['通讯录','addressBook','#7287a1'],
 ['入库登记','package','#3898ce'],['文档中心','folder','#ca9c55'],['资产领用','monitor','#4991bc'],['培训报名','graduation','#8091bc'],['用车申请','car','#55a0b0'],['研发项目','chip','#727bc3'],['全部应用','grid','#66869e']
]
const navs=[['首页','grid'],['流程中心','flow'],['应用中心','briefcase'],['企业公告','megaphone'],['知识文档','bookOpen'],['工作日程','calendar'],['通讯录','users'],['系统设置','settings']]
const news=[['公告','关于开展年度质量体系内审的通知'],['研发','新一代电源管理芯片完成验证'],['人事','十一月员工培训报名现已开放'],['制度','关于更新样品领用流程的通知'],['活动','产品技术交流会报名开启']]
const tasks=[['采购申请','采购部','铜框架样品采购申请'],['费用报销','销售部','华东客户拜访差旅报销'],['样品领用','研发部','电源芯片验证样品领用'],['合同审批','商务部','客户框架协议审批'],['出差申请','研发部','封装厂工艺交流申请']]
const agenda=['产品项目周例会','封装工艺评审','客户技术交流']
const slides=['功率芯片验证周报','新一代电源管理芯片完成验证','电源管理参考设计开放查阅']
const summaries=['温升、效率与保护测试进展已汇总至本周研发简报。','本轮完成高温与过载验证，可查阅测试记录和评审结论。','参考原理图、应用笔记与器件选型资料已整理。']
const artwork=['chip.webp','lab.webp','applications.webp']
const library=[
 ['产品选型手册','选型资料','24 个系列','bookOpen','按输入电压、负载电流和封装查询推荐型号。'],
 ['实验室开放日','技术活动','11 月 27 日','calendar','周五 14:00 在应用实验室演示电源效率和温升测试。'],
 ['应用技术笔记','参考设计','12 篇更新','chip','本月应用笔记收录低功耗设计、散热布局与参考波形。']
]
const collaborations=[
 ['车载电源样品验证','研发部 · 林晓','高温复测','11-26','进行中','样品接收 / 上板验证 / 高温复测 / 报告归档',2],
 ['华东客户首批送样','销售部 · 陈佳','签收回访','11-26','待反馈','选型确认 / 备样寄出 / 签收回访 / 结案',2],
 ['功率器件封装到料','采购部 · 周航','到料确认','11-27','待反馈','订单下达 / 到料确认 / 来料检验 / 入库',1],
 ['量产批次交付','供应链 · 李敏','发运复核','11-27','进行中','排产 / 质量放行 / 发运复核 / 客户签收',2],
 ['客户参考设计评审','应用部 · 张宁','评审归档','11-24','已完成','需求确认 / 方案设计 / 客户评审 / 评审归档',3]
]
const events=[['25','周三','器件验证周会','09:30','研发部'],['26','周四','客户样品复盘','14:00','销售部'],['27','周五','交付排产会','10:00','供应链']]
const icon=n=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(ICONS[n]||ICONS.grid)+'</svg>'
const button=(label,content,cls='')=>'<button type="button" class="'+cls+'" data-open="'+label+'">'+content+'</button>'
const more=name=>button(name,'更多 ›','more')
const panel=(title,body,cls='',tools='')=>'<section class="panel '+cls+'"><header><h2>'+title+'</h2>'+tools+'</header>'+body+'</section>'
function header(){return '<header class="mast"><div class="wordmark"><i>✦</i><b>芯华超科技</b></div>'+(variant==='E'?'<nav>'+['首页','统一待办','数据看板'].map(n=>button(n,n)).join('')+'</nav>':'')+'<div class="utility">'+button('搜索',''+icon('search'))+button('消息中心',icon('bell')+'<u></u>')+button('系统设置',icon('settings'))+button('个人中心','<i class="avatar">林</i><span>林晓</span>'+icon('chevronDown'))+'</div></header>'}
function side(){return '<aside>'+navs.map(([n,k],i)=>button(n,icon(k)+'<span>'+n+'</span>'+(i===1||i===5?'<i class="dot"></i>':''),i===0?'sel':'')).join('')+'<button class="fold" data-fold aria-label="收起或展开菜单">'+icon('menu')+'<span>收起菜单</span></button></aside>'}
function apps(items,cards){return '<div class="'+(cards?'app-grid':'quick-grid')+'">'+items.map(([n,k,color],i)=>button(n,'<i style="--tone:'+color+'">'+icon(k)+'</i><strong>'+n+'</strong>'+(cards?'<small>'+(i<7?'立即办理':'工作应用')+'</small>':''))).join('')+'</div>'}
function noticeList(){return '<div class="notices">'+news.map(([k,n],i)=>button(n,'<small class="badge b'+i+'">'+k+'</small><span>'+n+'</span><time>11-'+(25-i)+'</time>')).join('')+'</div>'}
function tasksList(filter=0){return '<div class="task-list">'+tasks.slice(filter?2:0).map(([k,dept,n],i)=>button(n,'<i style="--tone:'+shortcuts[i][2]+'">'+icon(shortcuts[i][1])+'</i><span>'+n+'</span><small>'+dept+'</small><time>11-'+(25-i)+'</time>')).join('')+'</div>'}
function agendaList(){return '<div class="agenda">'+agenda.map((n,i)=>button(n,'<time>'+['09:30','14:00','16:30'][i]+'</time><i></i><span>'+n+'</span>')).join('')+'</div>'}
let day=25
function calendar(){return '<div class="calendar"><div class="month"><strong>2026 年 11 月</strong><button data-day="25">今天</button></div><div class="days">'+['一','二','三','四','五','六','日'].map(n=>'<small>'+n+'</small>').join('')+'<i></i>'.repeat(6)+Array.from({length:30},(_,i)=>'<button data-day="'+(i+1)+'" class="'+(day===i+1?'today':'')+'">'+(i+1)+'</button>').join('')+'</div></div>'}
function schedule(){return '<div class="schedule">'+calendar()+'<div><h3>11 月 '+day+' 日 · 日程</h3>'+(day===25?agendaList():'<p class="empty">当日暂无安排</p>')+'</div></div>'}
let slide=0
function banner(){return '<div class="news-feature industry-feature" style="background-image:linear-gradient(90deg,#112a48eb,transparent 86%),url('+artwork[slide]+')"><div class="news-copy"><small>研发简报　/　11 月</small><h3>'+slides[slide]+'</h3><p>'+summaries[slide]+'</p>'+button(slides[slide],'阅读简报 ›','feature-button')+'</div></div><div class="dots">'+slides.map((n,i)=>'<button aria-label="切换至第 '+(i+1)+' 张" data-slide="'+i+'" class="'+(i===slide?'on':'')+'"></button>').join('')+'</div>'}
function resources(){return '<div class="resource-stack">'+library.map(([n,k,count,ic],i)=>button(n,'<i>'+icon(ic)+'</i><span><small>'+k+'</small><strong>'+n+'</strong></span><em>'+count+'</em>','resource r'+i)).join('')+'</div>'}
function buildE(){
 const rail=panel('技术与产品',resources(),'resource-panel')+panel('工作入口',apps(shortcuts.slice(0,6),false),'e-quick')
 const features=panel('公司动态','<div class="news-split"><div id="slides">'+banner()+'</div>'+noticeList()+'</div>','news-panel',more('企业新闻'))
 const briefs=panel('产品与应用','<div class="feature-pair">'+[[slides[1],'可靠性验证','lab.webp'],[slides[2],'应用设计','applications.webp']].map(([n,k,img])=>button(n,'<img alt="" src="'+img+'"><small>'+k+'</small><strong>'+n+'</strong>')).join('')+'</div>','products-panel')
 return '<main class="workspace-e"><div class="rail">'+rail+'</div><div class="main-e">'+features+'<div class="lower-e">'+briefs+panel('工作日程','<div id="schedule">'+schedule()+'</div>','schedule-panel',more('我的日程'))+'</div></div></main>'
}
function pipeline(filter='全部'){
 const items=collaborations.filter(r=>filter==='全部'||r[4]===filter)
 return '<div class="pipeline-table"><div class="pipe-head"><span>协同事项 / 负责人</span><span>当前节点</span><span>计划日期</span><span>状态</span></div>'+items.map(([n,who,node,date,status,steps,index])=>button(n,'<span><strong>'+n+'</strong><small>'+who+'</small></span><span>'+node+'<i class="track"><b style="width:'+((index+1)*25)+'%"></b></i></span><time>'+date+'</time><em class="state state-'+(['进行中','待反馈','已完成'].indexOf(status))+'">'+status+'</em>','pipe-row')).join('')+'</div>'
}
function buildF(){
 const week='<section class="week-strip"><div><strong>本周协同</strong><small>11 月 23 日 — 29 日</small></div>'+events.map(([date,weekday,n,time,team])=>button(n,'<time>'+date+'<small>'+weekday+'</small></time><span><strong>'+n+'</strong><small>'+time+' · '+team+'</small></span>')).join('')+'</section>'
 const filters='<div class="tabs">'+['全部','进行中','待反馈','已完成'].map((n,i)=>'<button data-pipe="'+n+'" class="'+(i?'':'active')+'">'+n+'</button>').join('')+'</div>'
 return '<main class="workspace-f"><div class="f-grid collab-grid">'+week+panel('跨部门事项','<div id="pipeline">'+pipeline()+'</div>','collab-board',filters)+panel('业务入口',apps(shortcuts.slice(0,8),false),'quick-panel')+panel('公告与制度',noticeList(),'',more('企业公告'))+panel('我的日程','<div id="schedule">'+schedule()+'</div>','compact-schedule')+'</div></main>'
}
document.getElementById('app').innerHTML=header()+'<div class="shell">'+side()+(variant==='E'?buildE():buildF())+'</div>'
const detail=document.querySelector('#detail')
function openDetail(label){
 const groups={'企业公告':news.map(x=>x[1]),'企业新闻':slides,'全部应用':shortcuts.map(x=>x[0]),'应用中心':shortcuts.map(x=>x[0]),'我的待办':tasks.map(x=>x[2]),'统一待办':tasks.map(x=>x[2]),'流程中心':tasks.map(x=>x[0]),'我的日程':agenda,'工作日程':agenda,'消息中心':news.slice(0,3).map(x=>x[1]),'通讯录':['销售部','研发部','采购部','人事部'],'文档中心':['员工手册','信息安全','费用制度'],'知识文档':['用印申请','出差管理'],'个人中心':['林晓 · 研发部'],'系统设置':['门户布局','个人偏好'],'数据看板':['销售业绩','采购进度','研发项目'],'信息安全':['账号与密码管理','业务资料分级','外发文件管理']}
 detail.querySelector('h2').textContent=label
 const body=detail.querySelector('.detail-body');body.replaceChildren()
 if(label==='搜索'){
  const input=document.createElement('input');input.placeholder='搜索应用或公告';body.append(input)
  const results=document.createElement('div');body.append(results)
  const search=()=>{results.innerHTML=[...groups['应用中心'],...groups['企业公告']].filter(n=>n.includes(input.value.trim())).map(n=>button(n,n)).join('')||'<p>暂无匹配项</p>'}
  input.oninput=search;search()
 }else if(collaborations.some(r=>r[0]===label)){
  const [,who,node,date,status,steps,index]=collaborations.find(r=>r[0]===label)
  body.innerHTML='<p>'+who+' · 计划 '+date+' · '+status+'</p><ol class="steps">'+steps.split(' / ').map((n,i)=>'<li class="'+(i<=index?'reached':'')+'">'+n+(n===node?' · 当前节点':'')+'</li>').join('')+'</ol>'
 }else if(library.some(r=>r[0]===label)){
  const [,type,count,,desc]=library.find(r=>r[0]===label);body.innerHTML='<small>'+type+' · '+count+'</small><p>'+desc+'</p>'
 }else if(events.some(r=>r[2]===label)){
  const [date,weekday,,time,team]=events.find(r=>r[2]===label);body.innerHTML='<p>11 月 '+date+' 日（'+weekday+'） '+time+' · '+team+'</p>'
 }else if(groups[label])body.innerHTML=groups[label].map(n=>button(n,n)).join('')
 else{
  const t=tasks.find(x=>x.includes(label)),i=slides.indexOf(label)
  body.innerHTML='<p>'+(i>=0?summaries[i]:t?t[2]+' · '+t[1]:agenda.includes(label)?'2026 年 11 月 25 日 · 工作日程':'芯华超 · '+label)+'</p>'
 }
 if(!detail.open)detail.showModal()
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return
 if(b.closest('#detail header'))return detail.close()
 if(b.hasAttribute('data-fold'))return document.body.classList.toggle('collapsed')
 if(b.dataset.slide!==undefined){slide=Number(b.dataset.slide);document.querySelector('#slides').innerHTML=banner();return}
 if(b.dataset.pipe){document.querySelector('#pipeline').innerHTML=pipeline(b.dataset.pipe);b.parentElement.querySelectorAll('button').forEach(i=>i.classList.toggle('active',i===b));return}
 if(b.dataset.day){day=Number(b.dataset.day);document.querySelector('#schedule').innerHTML=schedule();return}
 if(b.dataset.filter!==undefined){document.querySelector('#task-list').innerHTML=tasksList(Number(b.dataset.filter));b.parentElement.querySelectorAll('button').forEach(x=>x.classList.toggle('active',x===b));return}
 if(b.dataset.open==='首页'){if(detail.open)detail.close();window.scrollTo(0,0);return}
 if(b.dataset.open)openDetail(b.dataset.open)
})

