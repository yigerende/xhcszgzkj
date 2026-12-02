"""Production build motion comparison. Bounded browser lab; no data writes."""
import asyncio,json
from playwright.async_api import async_playwright
from smoke import ROOT,credentials
OUT=ROOT/'docs/verification/portal-navigation-motion'
CEO='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
PROBE="""async ({tabs})=>{
 const requests=[],durations=[],longTasks=[];const original=window.fetch;
 window.fetch=(...a)=>{requests.push(String(a[0]));return original(...a)};
 const observer=new PerformanceObserver(l=>longTasks.push(...l.getEntries().map(e=>e.duration)));observer.observe({type:'longtask'});
 const buttons=[...document.querySelectorAll(tabs+' button')];let animationCount=0;
 for(const i of [1,2,3,4,5,0]){
  const t=performance.now();buttons[i].click();
  await new Promise(done=>requestAnimationFrame(()=>{durations.push(performance.now()-t);done()}));
  animationCount=Math.max(animationCount,document.querySelector('.pd-grid').getAnimations().filter(a=>a.playState==='running').length);
  await new Promise(done=>setTimeout(done,240));
 }
 await new Promise(done=>setTimeout(done,350));
 observer.disconnect();window.fetch=original;
 return {durations,longTasks,animationCount,idleAnimations:document.querySelector('.pd-grid').getAnimations().filter(a=>a.playState==='running').length,requests:requests.filter(x=>!x.includes('/activity')).length,selected:buttons[0].classList.contains('active')};
}"""
async def main():
 samples=[];errors=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  ctx=await browser.new_context();page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  for mobile in [True,False]:
   for cpu in [1,4] if mobile else [1]:
    base='http://127.0.0.1:15178/m/' if mobile else 'http://127.0.0.1:15176/'
    await page.set_viewport_size(dict(width=390 if mobile else 1440,height=844 if mobile else 1000));await page.goto(base+'?portal='+CEO)
    if await page.locator('#password').count():
     await page.locator('#username').fill('admin');await page.locator('#password').fill(credentials['admin']);await page.locator('button[type=submit]').click()
    await page.locator('.pd-grid').wait_for();await page.wait_for_timeout(400)
    cdp=await ctx.new_cdp_session(page);await cdp.send('Emulation.setCPUThrottlingRate',dict(rate=cpu))
    for reduced in ['no-preference','reduce']:
     await page.emulate_media(reduced_motion=reduced)
     r=await page.evaluate(PROBE,dict(tabs='.pmt-tabs' if mobile else '.pd-pages'))
     r.update(surface='H5' if mobile else 'PC',cpuRate=cpu,reducedMotion=reduced)
     samples.append(r);OUT.joinpath('production-motion.json').write_text(json.dumps(dict(samples=samples,errors=errors,complete=False),indent=2),'utf-8');print('Animation sample',r['surface'],cpu,reduced,r['animationCount'],flush=True);assert r['selected'] and r['idleAnimations']==0
     assert r['animationCount']==0 if reduced=='reduce' else r['animationCount']<=1
     print(r['surface'],'CPU',cpu,reduced,'next paint ms',r['durations'],'requests',r['requests'],flush=True)
    await cdp.send('Emulation.setCPUThrottlingRate',dict(rate=1));await cdp.detach()
  await ctx.close();await browser.close()
 assert not errors
 for i in range(0,len(samples),2):assert samples[i]['requests']==samples[i+1]['requests']
 OUT.joinpath('production-motion.json').write_text(json.dumps(dict(samples=samples,errors=errors,complete=True,scope='Local production gzip preview, desktop Chromium with optional CPU4x; no network throttle; not field INP or real phone; only animation difference is isolated'),indent=2),'utf-8')
if __name__=='__main__':asyncio.run(main())
