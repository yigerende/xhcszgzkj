"""Production-build browser measurements with explicit emulated conditions."""
import os,json,time,math
from playwright.sync_api import sync_playwright,expect
from smoke import ROOT,login
from browser_performance import OBSERVER
OUT=ROOT/os.environ.get('XHC_VERIFICATION_DIR','docs/verification/engines-full-regression-20261117')/'system_browser_performance'
def quantile(v,p):return round(sorted(v)[max(0,math.ceil(len(v)*p)-1)],2)
def main():
 OUT.mkdir(parents=True,exist_ok=True);expect.set_options(timeout=20000);a=login('admin');samples=[];switches=[];errors=[]
 with sync_playwright() as pw:
  b=pw.chromium.launch()
  for mobile in [False,True]:
   base='http://127.0.0.1:'+('15178/m' if mobile else '15176')
   for i in range(8):
    c=b.new_context(viewport=dict(width=390 if mobile else 1366,height=844 if mobile else 768),is_mobile=mobile,has_touch=mobile)
    c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);c.add_init_script(OBSERVER);p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.set_default_timeout(20000)
    cdp=c.new_cdp_session(p);cdp.send('Network.enable');cdp.send('Network.setCacheDisabled',dict(cacheDisabled=True))
    if mobile:
     cdp.send('Emulation.setCPUThrottlingRate',dict(rate=4));cdp.send('Network.emulateNetworkConditions',dict(offline=False,latency=80,downloadThroughput=4*1024*1024/8,uploadThroughput=1024*1024/8))
    start=time.perf_counter();p.goto(base+'/');expect(p.locator('.pd-grid')).to_be_visible();expect(p.locator('.pd-loading')).to_have_count(0);ready=(time.perf_counter()-start)*1000;p.wait_for_timeout(650)
    m=p.evaluate('window.lab');m.update(surface='H5' if mobile else 'PC',sample=i+1,readyMs=round(ready,2));samples.append(m);(OUT/'samples.json').write_text(json.dumps(samples,indent=2),'utf8')
    if i==0:p.screenshot(path=str(OUT/('h5-cold.png' if mobile else 'pc-cold.png')))
    cdp.send('Network.setCacheDisabled',dict(cacheDisabled=False))
    if not mobile:
     start=time.perf_counter();p.get_by_role('button',name='消息通知',exact=True).click();p.wait_for_url('**/messages');p.wait_for_load_state('networkidle');switches.append(dict(route='messages',ms=round((time.perf_counter()-start)*1000,2)))
     start=time.perf_counter();p.go_back();expect(p.locator('.pd-grid')).to_be_visible();expect(p.locator('.pd-loading')).to_have_count(0);switches.append(dict(route='back-home',ms=round((time.perf_counter()-start)*1000,2)))
    c.close();print(m['surface']+' sample '+str(i+1)+' ready='+str(round(ready))+'ms',flush=True)
  b.close()
 metrics={surface:dict(samples=8,lcpP75=quantile([m['lcp'] for m in samples if m['surface']==surface],.75),readyP95=quantile([m['readyMs'] for m in samples if m['surface']==surface],.95),clsMax=max(m['cls'] for m in samples if m['surface']==surface)) for surface in ['PC','H5']}
 report=dict(conditions='Production gzip preview on loopback, administrator identity, 8 cold new browser contexts per surface. H5 Chromium emulation 390px, CPU 4x, 4Mbps down/1Mbps up, 80ms latency. Measured separately from sustained concurrency; not field INP or real phone.',metrics=metrics,samples=samples,switches=switches,errors=errors)
 (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps(metrics));assert not errors,errors
 for surface,budget in [('PC',2500),('H5',3000)]:assert metrics[surface]['lcpP75']<=budget,(surface,metrics[surface]);assert metrics[surface]['clsMax']<=.1,(surface,metrics[surface])
 print('PASS Cold-cache production UI meets LCP and layout-shift budgets',flush=True)
if __name__=='__main__':main()
