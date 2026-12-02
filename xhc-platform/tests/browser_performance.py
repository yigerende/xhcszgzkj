"""Cold-cache browser lab measurements. Event duration is NOT field INP."""
import asyncio,json,statistics,time,os
from playwright.async_api import async_playwright
from smoke import ROOT,credentials

OUT=ROOT/os.environ.get('XHC_BROWSER_LAB_OUT','docs/verification/performance/browser-lab');OUT.mkdir(parents=True,exist_ok=True)
OBSERVER="""window.lab={lcp:0,cls:0,events:[],longTasks:[]};
new PerformanceObserver(l=>l.getEntries().forEach(e=>window.lab.lcp=e.startTime)).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>l.getEntries().forEach(e=>{if(!e.hadRecentInput)window.lab.cls+=e.value})).observe({type:'layout-shift',buffered:true});
new PerformanceObserver(l=>l.getEntries().forEach(e=>{if(e.interactionId)window.lab.events.push({name:e.name,duration:e.duration,id:e.interactionId})})).observe({type:'event',buffered:true,durationThreshold:16});
new PerformanceObserver(l=>l.getEntries().forEach(e=>window.lab.longTasks.push(e.duration))).observe({type:'longtask',buffered:true});"""

async def main():
    measurements=[];switches=[];errors=[]
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True)
        ctx=await browser.new_context();page=await ctx.new_page();await page.goto('http://127.0.0.1:15176/')
        await page.locator('#username').fill('employee');await page.locator('#password').fill(credentials['employee']);await page.locator('button[type=submit]').click();await page.locator('.ep-welcome-banner').wait_for();await page.locator('.pd-grid>*').first.wait_for();await page.locator('.pd-loading').wait_for(state='hidden')
        state=await ctx.storage_state();await ctx.close()
        try:
            for mobile in [False,True]:
                for i in range(12):
                    ctx=await browser.new_context(storage_state=state,viewport={'width':390 if mobile else 1366,'height':844 if mobile else 768})
                    await ctx.add_init_script(OBSERVER);page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                    cdp=await ctx.new_cdp_session(page);await cdp.send('Network.enable');await cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
                    if mobile:
                        await cdp.send('Network.emulateNetworkConditions',{'offline':False,'latency':80,'downloadThroughput':4*1024*1024/8,'uploadThroughput':1024*1024/8})
                        await cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
                    started=time.perf_counter();await page.goto('http://127.0.0.1:'+('15178/m/' if mobile else '15176/'))
                    await page.locator('.m-greeting' if mobile else '.ep-welcome-banner').wait_for();await page.locator('.pd-grid>*').first.wait_for();await page.locator('.pd-loading').wait_for(state='hidden')
                    ready=(time.perf_counter()-started)*1000
                    await page.wait_for_timeout(650) # Observer settling, bounded measurement window.
                    m=await page.evaluate('({...window.lab,navigation:performance.getEntriesByType("navigation")[0].toJSON()})');m.update({'surface':'mobile' if mobile else 'portal','sample':i+1,'readyMs':round(ready,2)})
                    measurements.append(m)
                    if i==0:await page.screenshot(path=str(OUT/('mobile-cold.png' if mobile else 'portal-cold.png')),animations='disabled')
                    if not mobile:
                        await cdp.send('Network.setCacheDisabled',{'cacheDisabled':False})
                        for j in range(2):
                            start=time.perf_counter();await page.get_by_role('button',name='消息通知',exact=True).click();await page.locator('.message-center article').first.wait_for()
                            switches.append({'route':'messages','ms':round((time.perf_counter()-start)*1000,2)})
                            start=time.perf_counter();await page.get_by_role('navigation',name='顶部模块').get_by_role('link',name='工作门户',exact=True).click();await page.locator('.ep-welcome-banner').wait_for();await page.locator('.pd-grid>*').first.wait_for();await page.locator('.pd-loading').wait_for(state='hidden')
                            switches.append({'route':'home','ms':round((time.perf_counter()-start)*1000,2)})
                        m['interactionEvents']=await page.evaluate('window.lab.events')
                    await ctx.close()
                    print(('H5' if mobile else 'PC')+' cold '+str(i+1)+' ready '+str(round(ready))+'ms',flush=True)
        finally:await browser.close()
    def q(xs,p):return round(sorted(xs)[int((len(xs)-1)*p)],2) if xs else None
    metrics={}
    for surface in ['portal','mobile']:
        rows=[m for m in measurements if m['surface']==surface];metrics[surface]={'samples':len(rows),'lcpP75ms':q([m['lcp'] for m in rows],.75),'clsMax':max(m['cls'] for m in rows),'readyP95ms':q([m['readyMs'] for m in rows],.95)}
    for route in ['messages','home']:metrics['switch-'+route]={'count':len([m for m in switches if m['route']==route]),'p95ms':q([m['ms'] for m in switches if m['route']==route],.95)}
    durations=[e['duration'] for m in measurements for e in m.get('interactionEvents',[])]
    report={'metrics':metrics,'interactionEventDurationP75ms':q(durations,.75),'interactionEventCount':len(durations),'errors':errors,'conditions':'Production gzip preview on loopback, during 50-user backend load; 12 cold new browser contexts each. PC desktop CPU/unthrottled. H5 desktop Chromium emulation, 390px, CPU4x, 4Mbps down/1Mbps up, 80ms latency. Not real phone/Feishu nor field INP. Event entries under 16ms are omitted; observer settling window 650ms after main content ready.','samples':measurements,'switches':switches}
    (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(metrics,indent=2));assert not errors,errors

if __name__=='__main__':asyncio.run(main())
