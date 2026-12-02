"""Repeat outliers and mobile journeys with visible business-level ready markers."""
from measure import BASE,context,instrument,login,write,router,READY
from playwright.sync_api import sync_playwright
def focus(b,s,u):
 result=[];details=[]
 options=s.get('http://127.0.0.1:18080/api/portal/options?pageSize=100').json()['items']
 buy='/portals/'+next(x['id'] for x in options if x['name']=='采购库存门户')
 cases={'PC':[('/crm/overview','销售工作台','.pd-grid [data-widget]:visible, .crm-page-head:visible'),(buy,'采购库存门户','.pc-hub-heading')],
        '后台':[('/navigation','应用与菜单','.menu-management [data-menu-id]'),('/audit','审计中心','.el-table__body tbody tr')],
        'H5':[('/modules/crm','销售工作台','.m-main h1, .m-main h2'),('/modules/supply','采购库存工作台','.m-main h1, .m-main h2')]}
 for surface,pairs in cases.items():
  mobile=surface=='H5';c=context(b,s,mobile);p=c.new_page();instrument(p)
  if mobile:
   cdp=c.new_cdp_session(p);cdp.send('Network.enable');cdp.send('Emulation.setCPUThrottlingRate',{'rate':4});cdp.send('Network.emulateNetworkConditions',dict(offline=False,latency=80,downloadThroughput=524288,uploadThroughput=131072))
  p.goto(BASE[surface]+'/');router(p)
  for path,name,sel in pairs*8:
   try:
    start=p.evaluate("async path=>{let t=performance.now();await document.querySelector('#app').__vue_app__.config.globalProperties.$router.push(path);return t}",path)
    p.locator(sel).first.wait_for(timeout=9000)
    marker=p.evaluate("t=>new Promise(done=>requestAnimationFrame(()=>done(Math.round(performance.now()-t))))",start)
    r=p.evaluate(READY,start)
    r['ready']=max(marker,r['ready'])
    result.append(dict(surface=surface,path=path,name=name,marker=marker,**r))
   except Exception as e:result.append(dict(surface=surface,path=path,name=name,error=str(e)[:150]))
   write('focus.json',result)
  c.close()
 # Capture candidates and largest transferred resources once to attribute cold start.
 for surface in ('PC','H5','后台'):
  mobile=surface=='H5';c=context(b,s,mobile);p=c.new_page();instrument(p)
  cdp=c.new_cdp_session(p);cdp.send('Network.enable');cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
  if mobile:
   cdp.send('Emulation.setCPUThrottlingRate',{'rate':4});cdp.send('Network.emulateNetworkConditions',dict(offline=False,latency=80,downloadThroughput=524288,uploadThroughput=131072))
  p.add_init_script("""window.candidates=[];new PerformanceObserver(l=>{for(const e of l.getEntries())window.candidates.push({t:Math.round(e.startTime),tag:e.element?.tagName,css:e.element?.className?.toString().slice(0,95),asset:e.url?new URL(e.url).pathname:null})}).observe({type:'largest-contentful-paint',buffered:true});""")
  p.goto(BASE[surface]+'/');p.wait_for_timeout(5500)
  details.append(dict(surface=surface,browser=b.version,candidates=p.evaluate('window.candidates'),resources=p.evaluate("""()=>performance.getEntriesByType('resource').map(e=>({path:new URL(e.name).pathname,size:e.transferSize,end:Math.round(e.responseEnd)})).sort((a,b)=>b.size-a.size).slice(0,8)""")))
  c.close()
 write('cold-diagnostics.json',details)
if __name__=='__main__':
 s=login('admin');u=s.get('http://127.0.0.1:18080/api/auth/me').json()
 with sync_playwright() as w:
  b=w.chromium.launch();focus(b,s,u);b.close()

