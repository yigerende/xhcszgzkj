(()=>{
  'use strict';
  const $=s=>document.querySelector(s),cards=[...document.querySelectorAll('.role-card')];
  const templates=JSON.parse($('#expert-data').textContent),byId=new Map(templates.map(x=>[x.template_id,x]));
  const creationRule=$('#creation-rule').textContent;
  let toastTimer,filterTimer,printState=[];
  function toast(message){clearTimeout(toastTimer);$('#toast').textContent=message;$('#toast').hidden=false;toastTimer=setTimeout(()=>{$('#toast').hidden=true},4200)}
  function filter(){
    const query=$('#search').value.trim().toLocaleLowerCase(),dept=$('#department').value;
    let count=0;
    for(const card of cards){card.hidden=!((dept==='all'||card.dataset.dept===dept)&&card.dataset.search.toLocaleLowerCase().includes(query));if(!card.hidden)count++}
    for(const section of document.querySelectorAll('.department'))section.hidden=![...section.querySelectorAll('.role-card')].some(c=>!c.hidden);
    $('#result-count').textContent=`显示 ${count} / ${cards.length} 个岗位`;
    $('#empty').hidden=count>0;
    for(const link of document.querySelectorAll('[data-pick]'))link.classList.toggle('active',link.dataset.pick===dept);
  }
  function getTemplate(card){const base=byId.get(card.dataset.template),instructions=card.querySelector('.prompt').textContent;return {...base,instructions,creation_request:creationRule+'\n\n请按以下完整岗位规范生成专家：\n\n'+instructions}}
  function download(name,text,type){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.hidden=true;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500)}
  function openCopy(text){$('#copy-text').value=text;$('#copy-dialog').showModal();$('#copy-text').focus();$('#copy-text').select()}
  async function copy(text){try{if(!navigator.clipboard?.writeText)throw Error('unavailable');await navigator.clipboard.writeText(text);toast('完整创建指令已复制。请在目标平台核对依赖并保存草稿。')}catch{openCopy(text)}}
  $('#search').addEventListener('input',()=>{clearTimeout(filterTimer);filterTimer=setTimeout(filter,100)});
  $('#department').addEventListener('change',filter);
  $('#reset').addEventListener('click',()=>{$('#search').value='';$('#department').value='all';filter()});
  $('#expand').addEventListener('click',()=>{for(const card of cards)if(!card.hidden)card.querySelector('.expert').open=true;toast('已展开当前筛选范围内的专家模板')});
  $('#collapse').addEventListener('click',()=>{for(const card of cards)for(const d of card.querySelectorAll('details'))d.open=false});
  $('#download-all').addEventListener('click',()=>{download('芯华超-47岗位专家设计模板.json',JSON.stringify({format:'xhc-expert-design-library',version:'1.0',date:'2026-11-02',notice:'设计模板，不是运行配置；未创建或发布任何专家。需绑定真实资源、权限、凭据引用并评测审核。',templates:cards.map(getTemplate)},null,2),'application/json;charset=utf-8');toast('已生成 47 份专家设计模板；不含账号或密钥。')});
  document.addEventListener('click',event=>{
    const button=event.target.closest('[data-action]');
    if(button){const card=button.closest('.role-card'),template=getTemplate(card),name=template.name;
      if(button.dataset.action==='copy')void copy(template.creation_request);
      if(button.dataset.action==='txt')download(name+'-创建指令.txt',template.creation_request,'text/plain;charset=utf-8');
      if(button.dataset.action==='json')download(name+'-设计模板.json',JSON.stringify(template,null,2),'application/json;charset=utf-8');
    }
    const nav=event.target.closest('[data-pick]');
    if(nav){event.preventDefault();$('#department').value=nav.dataset.pick;$('#search').value='';filter();document.getElementById(nav.dataset.pick==='all'?'roles':'dept-'+nav.dataset.pick).scrollIntoView()}
    const anchor=event.target.closest('a[href^="#source-"]');
    if(anchor){event.preventDefault();$('.source-details').open=true;document.getElementById(anchor.getAttribute('href').slice(1))?.scrollIntoView()}
  });
  $('#close-copy').addEventListener('click',()=>$('#copy-dialog').close());
  $('#select-copy').addEventListener('click',()=>{$('#copy-text').focus();$('#copy-text').select()});
  $('#print').addEventListener('click',()=>window.print());
  window.addEventListener('beforeprint',()=>{printState=[...document.querySelectorAll('details')].map(d=>[d,d.open]);for(const [d]of printState)if(!d.classList.contains('prompt-detail'))d.open=true});
  window.addEventListener('afterprint',()=>{for(const[d,open]of printState)d.open=open;printState=[]});
  $('#acceptance-download').addEventListener('click',()=>{download('专家验收记录-待填写.csv','\ufeff专家ID,专家版本,测试用例,执行用户及权限范围,来源版本,输入,期望结果,实际结果,差异,人工处理,回执或审计链接,总耗时分钟,费用,验收状态,验收人,日期\r\n,,,,,,,,,,,,,待执行,,\r\n','text/csv;charset=utf-8')});
  filter();
})();
