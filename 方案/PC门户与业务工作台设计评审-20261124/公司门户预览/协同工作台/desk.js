const $=s=>document.querySelector(s);
const tones=[['#eeebfe','#6353ba'],['#e4effd','#3985bc'],['#def4ed','#269781'],['#fff1d5','#b97918'],['#fbe8ed','#c5637a']];
const tone=i=>'--bg:'+tones[i][0]+';--fg:'+tones[i][1];
const icon=n=>'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">'+ICONS[n]+'</svg>';
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon));
const metrics=[
 ['项目总数','128','较上月','↑ 12','briefcase','已建档的电源方案、客户定制及验证项目，共 128 项。'],
 ['进行中项目','32','较上月','↑ 6','folder','32 项正在设计、打样或客户验证阶段。'],
 ['本月送样','264','较上月','↑ 18 批','package','本月已寄出的工程样品批次，按寄送记录汇总。'],
 ['完成验证','186','较上月','↑ 27 项','clipboardCheck','本月已经记录验证结论的测试项。'],
 ['本月交付额','¥78,650','较上月','↑ 8.2%','wallet','本月已完成交付的方案与样品订单金额。']
];
const tasks=[
 ['确认 PD65W 样机温升曲线','65W 氮化镓快充','紧急','今天 14:30',4,'复核满载测试记录，确认关键器件的峰值温度。'],
 ['评审 PD30W 参考设计','30W 双口充电方案','高','今天 16:00',3,'核对原理图、器件清单和双口功率分配策略。'],
 ['登记客户送样签收','20W 快充适配器','普通','明天 10:00',1,'核对寄送批次，登记签收记录和后续上板验证安排。'],
 ['复核来料抽检记录','电源管理芯片','普通','11-27 14:00',1,'检查抽检批次及对应的采购入库记录。']
];
const projects=[
 ['65W 氮化镓快充',75,'chip',1,'样机验证'],['30W 双口充电方案',60,'bolt',0,'原理图评审'],
 ['20W 快充适配器',100,'clipboardCheck',2,'已完成交付'],['车载电源参考设计',45,'car',3,'样板调试']
];
const members=[['陈悦','应用工程师',0,'在线'],['周恒','硬件研发工程师',1,'在线'],['林晓','项目负责人',2,'在线'],['许宁','品质工程师',3,'离线']];
const notices=[['样品寄送规范更新','寄送前请核对型号、批次、数量及收件人。','10:30','package',1],['研发评审资料已更新','PD30W 原理图和 BOM 已归入项目资料。','09:15','file',2],['月末对账提醒','请在本周内完成采购单据和入库记录核对。','昨天','calendar',3]];
const actions=[['研发立项','填写项目名称、负责人、预期功率与验证目标。'],['客户送样','选择客户和样品型号，填写数量与寄送信息。'],['技术支持申请','登记客户应用场景、问题描述与关联方案。']];
const details=new Map(),groups=new Map();
const record=(name,description)=>{details.set(name,description);return name};
const btn=(name,cls,body,style='')=>'<button class="'+cls+'" data-item="'+name+'" style="'+style+'">'+body+'</button>';
$('#metrics').innerHTML=metrics.map(([n,v,base,delta,g,desc],i)=>btn(record(n,desc),'metric','<span><span class="name">'+n+'</span><strong>'+v+'</strong><small>'+base+'<b>'+delta+'</b></small></span><span class="symbol">'+icon(g)+'</span>',tone(i))).join('');
$('#tasks').innerHTML=tasks.map(([n,proj,rank,time,i,desc])=>'<div class="task-line"><input type="checkbox" aria-label="完成'+n+'">'+btn(record(n,proj+' · '+time+'。'+desc),'task-info','<b>'+n+'</b><span class="tag">'+rank+'</span><small>项目 · '+proj+'</small>',tone(i))+'<time>'+time+'</time></div>').join('');
$('#projects').innerHTML=projects.map(([n,val,g,i,state])=>btn(record(n,state+'，项目进度 '+val+'%。'),'project','<span class="mini">'+icon(g)+'</span><b>'+n+'</b><progress aria-label="完成度" max="100" value="'+val+'"></progress><output>'+val+'%</output>',tone(i))).join('');
$('#team').innerHTML=members.map(([n,role,i,status])=>btn(record(n,role+' · '+status),'person','<span class="avatar">'+n[0]+'</span><span><b>'+n+'</b><small>'+role+'</small></span><em>'+status+'</em>',tone(i))).join('');
$('#notices').innerHTML=notices.map(([n,desc,time,g,i])=>btn(record(n,desc),'notice','<span class="mini">'+icon(g)+'</span><span><b>'+n+'</b><small>'+desc+'</small></span><time>'+time+'</time>',tone(i))).join('');
actions.forEach(([n,d])=>record(n,d));
Object.entries({'待办任务':tasks,'项目进度':projects,'协作团队':members,'系统通知':notices,'快速发起':actions}).forEach(([k,v])=>groups.set(k,v.map(a=>a[0])));
groups.set('常用入口',['快速发起','待办任务','项目进度','协作团队','系统通知']);
const dlg=$('dialog'),body=$('.dialog-body');
function list(el,items){
  el.replaceChildren();
  items.forEach(n=>{const b=document.createElement('button');b.className='result';b.textContent=n;b.onclick=()=>open(n);el.append(b)});
  if(!items.length)el.textContent='没有匹配的结果。';
}
function open(name){
  dlg.querySelector('h2').textContent=name;body.replaceChildren();
  if(groups.has(name))list(body,groups.get(name));else body.textContent=details.get(name);
  if(!dlg.open)dlg.showModal();
}
function search(){
  dlg.querySelector('h2').textContent='搜索工作台';body.innerHTML='<input aria-label="搜索关键词" placeholder="项目、任务、人员或资料"><div></div>';
  const input=body.querySelector('input'),result=body.querySelector('div');
  function filter(){list(result,[...details.keys()].filter(n=>n.includes(input.value.trim())).slice(0,12))}
  input.oninput=filter;filter();if(!dlg.open)dlg.showModal();input.focus();
}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.group||b.dataset.item)open(b.dataset.group||b.dataset.item);if(b.hasAttribute('data-search'))search()});
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();search()}});
$('.close').onclick=()=>dlg.close();
const series={
 '本月':[['11-01','11-03','11-05','11-07','11-09','11-11','11-13','11-15','11-17','11-19','11-21','11-23','11-25'],[3,4,4,5,4,6,5,7,8,7,9,6,7],[1,2,2,3,2,4,3,4,3,4,5,3,4]],
 '近七天':[['11-19','11-20','11-21','11-22','11-23','11-24','11-25'],[7,5,9,7,6,6,7],[4,3,5,4,3,2,4]],
 '本季度':[['10月上旬','10月中旬','10月下旬','11月上旬','11月中旬','11月下旬'],[12,19,16,21,26,22],[7,10,9,14,12,15]]
};
const chart=$('#chart');let active=-1;
function draw(){
  const [dates,a,b]=series[$('#period').value],width=Math.max(240,chart.clientWidth),height=chart.clientHeight,left=26,right=14,top=14,bottom=26;
  const ceiling=Math.ceil(Math.max(...a,...b)/5)*5,axis=height-bottom;
  const x=i=>left+(width-left-right)*i/(dates.length-1),y=v=>axis-(axis-top)*v/ceiling;
  function line(data){
    const pts=data.map((v,i)=>[x(i),y(v)]);let path='M'+pts[0].join(' ');
    for(let i=1;i<pts.length;i++){
      const prev=pts[i-1],cur=pts[i],before=pts[Math.max(0,i-2)],after=pts[Math.min(pts.length-1,i+1)];
      path+=' C'+[prev[0]+(cur[0]-before[0])/6,prev[1]+(cur[1]-before[1])/6,cur[0]-(after[0]-prev[0])/6,cur[1]-(after[1]-prev[1])/6,...cur].join(' ');
    }
    return path;
  }
  let content='<defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#759bed" stop-opacity=".14"/><stop offset="1" stop-color="#759bed" stop-opacity="0"/></linearGradient></defs>';
  for(let n=0;n<=5;n++){const value=n*ceiling/5;content+='<path d="M'+left+' '+y(value)+' H'+(width-right)+'" stroke="#ecf0f6"/><text x="'+(left-6)+'" y="'+(y(value)+3)+'" text-anchor="end">'+value+'</text>'}
  dates.forEach((v,i)=>{if(i%Math.ceil(dates.length/(width<350?4:7))===0||i===dates.length-1)content+='<text x="'+x(i)+'" y="'+(height-5)+'" text-anchor="'+(i===dates.length-1?'end':'middle')+'">'+v+'</text>'});
  content+='<path d="'+line(a)+' L'+x(a.length-1)+' '+axis+' L'+x(0)+' '+axis+' Z" fill="url(#fill)"/>';
  [a,b].forEach((data,j)=>{content+='<path d="'+line(data)+'" fill="none" stroke="'+(j?'#60b6a2':'#6588ce')+'" stroke-width="2.4"/>'});
  if(active>=0){
    content+='<path d="M'+x(active)+' '+top+' V'+axis+'" stroke="#a7b6d6" stroke-dasharray="3 4"/>';
    [a,b].forEach((data,j)=>content+='<circle cx="'+x(active)+'" cy="'+y(data[active])+'" r="4" fill="'+(j?'#52ab98':'#587dc6')+'" stroke="white" stroke-width="2"/>');
  }
  chart.innerHTML='<svg viewBox="0 0 '+width+' '+height+'" font-size="10" font-family="Segoe UI,sans-serif" fill="#64738a">'+content+'</svg>';
  if(active>=0){const tip=document.createElement('div');tip.className='tip';tip.style.left=Math.min(width-111,x(active)+9)+'px';tip.style.top=Math.max(1,y(a[active])-35)+'px';tip.innerHTML='<b>'+dates[active]+'</b><span>新增项目　'+a[active]+'</span><span>完成项目　'+b[active]+'</span>';chart.append(tip)}
}
chart.onpointermove=e=>{const count=series[$('#period').value][0].length;active=Math.max(0,Math.min(count-1,Math.round((e.clientX-chart.getBoundingClientRect().left-26)/(chart.clientWidth-40)*(count-1))));draw()};
chart.onpointerleave=()=>{active=-1;draw()};
chart.onkeydown=e=>{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();active=Math.max(0,Math.min(series[$('#period').value][0].length-1,active+(e.key==='ArrowRight'?1:-1)));draw()};
$('#period').onchange=()=>{active=-1;draw()};new ResizeObserver(draw).observe(chart);
