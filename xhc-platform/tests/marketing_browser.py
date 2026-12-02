"""Public DOM regression of configured marketing desktop/admin/mobile pages."""
import json,time,uuid
from smoke import ROOT,credentials,login,call,check,checks
import flow_start_catalog_browser as browser
from supply_operations_browser import b
browser.session='marketing_'+uuid.uuid4().hex[:8]
value=browser.value
OUT=ROOT/'docs/verification/marketing';OUT.mkdir(parents=True,exist_ok=True)
timings=[]
a=login('admin');receipt=json.loads((ROOT/'.local/application-marketing-collaboration-receipt.json').read_text('utf-8'))
menus=call(a,'GET','/api/admin/menus').json();paths={m['id']:m['path'] for m in menus}
def open_page(url,selector):
 b(['open',url],['wait','--fn',"!!document.querySelector('#username')||document.body.innerText.includes('营销')||!!document.querySelector('.sidebar')"])
 if value("!!document.querySelector('#username')"):b(['fill','#username','admin'],['fill','#password',credentials['admin']],['click','.xhc-login-submit'])
 b(['open',url],['wait',selector])
try:
 b(['set','viewport','1366','900'])
 portal='http://127.0.0.1:5173/portals/'+receipt['portal:营销业务工作台'];open_page(portal,'.ep-portal-page')
 check('Configurable salesperson portal visible',value("document.body.innerText.includes('我的客户')&&document.body.innerText.includes('我的商机')&&document.body.innerText.includes('我的报价')"))
 check('Portal has no horizontal viewport overflow',value('document.documentElement.scrollWidth<=innerWidth+2'))
 b(['screenshot',str(OUT/'marketing-portal.png')])
 model='http://127.0.0.1:5173'+paths[receipt['menus']['mk_demand']];open_page(model,'.mw-heading')
 b(['screenshot',str(OUT/'marketing-demand.png')])
 check('Configured enterprise ledger rendered',value("document.body.innerText.includes('客户需求')&&document.body.innerText.includes('新增')"))
 # Public link navigation timing excludes CLI scheduling overhead: record from click to usable DOM.
 for target in ['mk_feedback','mk_demand']:
  href=paths[receipt['menus'][target]]
  js="""(()=>{window.__navTiming={};const href=HREF;document.addEventListener('click',function listen(e){const link=e.target.closest('a');if(!link||link.getAttribute('href')!==href)return;document.removeEventListener('click',listen,true);const start=performance.now();const poll=()=>{const ready=location.pathname===href&&document.querySelector('.mw-list-heading')?.innerText.includes(TITLE)&&!document.querySelector('.mw [aria-busy=true]');if(ready){window.__navTiming={readyMs:performance.now()-start};return;}requestAnimationFrame(poll)};requestAnimationFrame(poll)},true);return true})()""".replace('HREF',json.dumps(href)).replace('TITLE',json.dumps('客户验证反馈' if target=='mk_feedback' else '客户需求'))
  b(['eval',js],['click','a[href="'+href+'"]'],['wait','--fn','Boolean(window.__navTiming.readyMs)']);timings.append(value('window.__navTiming'))
 check('Configured menu switching becomes usable within local 1.5s budget',all(x['readyMs']<1500 for x in timings))
 open_page('http://127.0.0.1:15174/crm','.crm-admin-card');b(['find','text','销售与交易','click','--exact'],['wait','.snapshot-mappings'],['eval',"document.querySelector('.snapshot-mappings').scrollIntoView({block:'start'});true"],['screenshot',str(OUT/'crm-snapshot-config.png')])
 check('CRM full snapshot mapping editor visible',value("document.body.innerText.includes('完整审批快照字段映射')&&document.body.innerText.includes('产品')"))
 open_page('http://127.0.0.1:15174/models?model=mk_demand','.studio-tabs');b(['find','text','应用视图','click','--exact'],['wait','.entry-mappings'],['screenshot',str(OUT/'crm-source-mappings.png')])
 check('CRM source mapping is editable in standard model studio',value("document.querySelector('.entry-mappings').innerText.includes('从来源单据新建时带值')"))
 b(['set','viewport','390','844']);open_page('http://127.0.0.1:15175/m'+paths[receipt['menus']['mk_demand']],'.mw.mobile')
 b(['screenshot',str(OUT/'marketing-mobile.png')]);check('H5 configured model renders without viewport overflow',value('document.documentElement.scrollWidth<=innerWidth+2'))
finally:
 (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,navigation=timings),ensure_ascii=False,indent=2),'utf-8')
 try:b(['close'])
 except Exception:pass
