"""Read-only browser sampling against the five local production-build preview origins."""
import json, math, random, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login
from browser_performance import OBSERVER

BASE={'PC':'http://127.0.0.1:15176','H5':'http://127.0.0.1:15178/m','后台':'http://127.0.0.1:15177','助手PC':'http://127.0.0.1:15181','助手H5':'http://127.0.0.1:15182/m'}
LAND={'PC':'.pd-grid > *','后台':'.ep-activity-list, #content h1','H5':'.mobile-applications a, .mobile-applications button, .m-main .module-function-catalog','助手PC':'textarea, .assistant-workbench, .assistant-shell','助手H5':'textarea, .assistant-workbench, .assistant-shell'}
def write(name,v):
 (OUT/name).write_text(json.dumps(v,ensure_ascii=False,indent=1),'utf8')
def router(p):
 p.wait_for_function("!!document.querySelector('#app')?.__vue_app__?.config.globalProperties.$router")
def instrument(p):
 p.add_init_script(OBSERVER+"""
 window.perfFetch={count:0,last:0};
 const f=window.fetch;
 window.fetch=async (...args)=>{
  const u=new URL(typeof args[0]==='string'?args[0]:args[0].url,location.origin);
  if(!u.pathname.startsWith('/api/') || /activity|heartbeat/.test(u.pathname))return f(...args);
  const q=window.perfFetch;q.count++;q.last=performance.now();
  try{return await f(...args)}finally{q.count--;q.last=performance.now()}
 };
 performance.setResourceTimingBufferSize(8000);
 """)
READY=r"""async (start)=>{
 const next=()=>new Promise(resolve=>requestAnimationFrame(resolve));
 const app=document.querySelector('#app'),route=app.__vue_app__.config.globalProperties.$router.currentRoute.value.path;
 const limit=performance.now()+8500;
 let stamp=0,visible=false;
 do{
  await next();
  const main=document.querySelector('main#content,main.m-main,main:not([hidden]),.ep-portal-body')||app;
  const busy=Array.from(main.querySelectorAll('[aria-busy=true],.pd-loading,.navigation-pending,.ep-loading,.cw-loading')).some(e=>e.getClientRects().length);
  visible=main.innerText.trim().length>1 && !busy && !main.inert;
  if(!visible || window.perfFetch.count){stamp=0;continue}
  if(!stamp)stamp=performance.now();
  if(performance.now()-Math.max(stamp,window.perfFetch.last)>=130)break;
 }while(performance.now()<limit);
 const rs=performance.getEntriesByType('resource').filter(e=>e.startTime>=start && e.name.includes('/api/') && !/activity|heartbeat/.test(e.name));
 const api=rs.map(e=>({path:new URL(e.name).pathname,ms:Math.round(e.duration),status:e.responseStatus||0,queue:Math.round(e.requestStart?Math.max(0,e.requestStart-e.fetchStart):0),end:Math.round(e.responseEnd-start)}));
 const ready=Math.max(stamp-start,...api.map(e=>e.end));
 return {route,ready:Math.round(ready),timedOut:performance.now()>=limit,visible,api,longTasks:performance.getEntriesByType('longtask').filter(t=>t.startTime>=start).map(t=>Math.round(t.duration))};
}"""
def context(b,s,mobile=False):
 c=b.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 900},is_mobile=mobile,has_touch=mobile)
 c.add_cookies([dict(name=a.name,value=a.value,domain='127.0.0.1',path='/') for a in s.cookies])
 return c
def cold(b,s):
 res=[]
 for surface in BASE:
  mobile=surface in ('H5','助手H5')
  for i in range(8 if surface in ('H5','后台','PC') else 3):
   c=context(b,s,mobile);p=c.new_page();instrument(p);cdp=c.new_cdp_session(p)
   try:
    cdp.send('Network.enable');cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
    if mobile:
     cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
     cdp.send('Network.emulateNetworkConditions',dict(offline=False,latency=80,downloadThroughput=524288,uploadThroughput=131072))
    p.goto(BASE[surface]+'/',wait_until='commit',timeout=25000)
    p.locator(LAND[surface]).first.wait_for(state='visible',timeout=18000)
    ready=round(p.evaluate('performance.now()'));p.wait_for_timeout(1100)
    data=p.evaluate('window.lab')
    if not data['lcp']:raise ValueError('LCP absent')
    res.append(dict(surface=surface,i=i,ready=ready,lcp=data['lcp'],cls=data['cls'],longTasks=data['longTasks'],path=urlsplit(p.url).path))
   except Exception as exc:
    res.append(dict(surface=surface,i=i,error=str(exc)[:150],path=urlsplit(p.url).path))
   finally:c.close()
   write('cold.json',res)
   if 'error' in res[-1]:break
  print('cold',surface,res[-1],flush=True)
def catalog(u):
 menu={m['path']:m['name'] for m in u['menus'] if m.get('path') and m['path']!='/assistant'}
 mobile={**menu,**{a['path']:a['name'] for a in u.get('applications',[]) if a.get('path') and a['path']!='/assistant'}}
 admin=dict(re.findall(r"path:'([^']+)',name:'([^']+)'",(ROOT/'packages/shared/catalog.ts').read_text('utf8').split('export const adminGroups=')[1]))
 return {'PC':menu,'后台':admin,'H5':mobile}
def routes(b,s,u,repeats=False):
 inventories=catalog(u); out=[]
 if not repeats:write('inventory.json',inventories)
 for surface,items in inventories.items():
  pctx=context(b,s,surface=='H5');p=pctx.new_page();instrument(p)
  errors=[];p.on('pageerror',lambda e:errors.append(str(e)[:180]))
  p.goto(BASE[surface]+'/');router(p)
  paths=list(items);random.Random(2511).shuffle(paths)
  if repeats:
   byname=['CEO驾驶舱','采购库存门户','研发门户','人事门户','模型','CRM 管理','采购库存管理','财务管理','人事管理']
   popular={'/','/crm/customers','/crm/orders','/requests/new','/requests/tasks','/documents','/audit','/permissions','/workflows','/models','/modules/supply','/modules/crm'}
   paths=[k for k in paths if k in popular or (items[k] in byname and not k.startswith(('/model-view/','/ledger/','/workspace/')))]
   paths*=8
  for i,path in enumerate(paths):
   try:
    if p.evaluate("document.querySelector('#app').__vue_app__.config.globalProperties.$router.currentRoute.value.path")==path:
     p.evaluate("p=>document.querySelector('#app').__vue_app__.config.globalProperties.$router.push(p)",'/notices' if surface!='后台' else '/settings')
    errors.clear()
    start=p.evaluate("async path=>{let start=performance.now(); await document.querySelector('#app').__vue_app__.config.globalProperties.$router.push(path);return start}",path)
    r=p.evaluate(READY,start)
    r['longTasks']=p.evaluate("start=>window.lab.longTasks.slice(start)",p.__dict__.get('_seen_tasks',0))
    p._seen_tasks=p.evaluate("window.lab.longTasks.length")
    if errors:r['errors']=errors[:]
   except Exception as exc:
    r={'error':str(exc)[:160]}
    p.goto(BASE[surface]+'/');router(p)
   out.append(dict(surface=surface,path=path,name=items[path],**r))
   if i%35==0:
    write('repeat.json' if repeats else 'routes.json',out);print(surface,i,len(paths),flush=True)
  pctx.close(); write('repeat.json' if repeats else 'routes.json',out)
if __name__=='__main__':
 s=login('admin');u=s.get('http://127.0.0.1:18080/api/auth/me').json()
 with sync_playwright() as w:
  b=w.chromium.launch()
  for phase in sys.argv[1:] or ['cold','routes','repeat']:
   cold(b,s) if phase=='cold' else routes(b,s,u,phase=='repeat')
  b.close()

