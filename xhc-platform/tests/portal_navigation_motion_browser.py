"""Read-only UI and motion verification; no published configuration changes."""
import asyncio,json,time,os
from pathlib import Path
from playwright.async_api import async_playwright
from smoke import ROOT,credentials
OUT=ROOT/'docs/verification/portal-navigation-motion';OUT.mkdir(parents=True,exist_ok=True)
manifest=json.loads((ROOT/'docs/verification/portal-focus/manifest.json').read_text('utf-8'))
checks=[];samples=[];errors=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
 assert ok,name
async def ready(page):
 await page.locator('.pd-grid').wait_for()
 await page.wait_for_function("document.querySelector('.pd-mobile,.ep-portal-page')?.getAttribute('aria-busy')==='false'")
async def login(page,base,mobile=False):
 await page.goto(base)
 if await page.locator('input[type=password]').count():
  await page.locator('#username').fill('admin');await page.locator('#password').fill(credentials['admin']);await page.locator('button[type=submit]').click()
 await ready(page)
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  ctx=await browser.new_context(viewport=dict(width=390,height=844),reduced_motion='no-preference')
  page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  await login(page,'http://127.0.0.1:15175/m/',True)
  initial=await page.locator('.pd-grid').evaluate('(e)=>e.getBoundingClientRect().y')
  check('Employee portal has no extra navigation row',await page.locator('.portal-mobile-tools').count()==0 and initial==168.5)
  await page.screenshot(path=str(OUT/'employee-unchanged.png'))
  tabCount=0
  for portal in manifest:
   await page.goto('http://127.0.0.1:15175/m/?portal='+portal['id']);await ready(page)
   for width in [360,390,414]:
    await page.set_viewport_size(dict(width=width,height=844))
    size=await page.evaluate("({overflow:document.documentElement.scrollWidth>innerWidth,height:document.querySelector('.portal-mobile-tools')?.getBoundingClientRect().height||0})")
    check(portal['name']+' '+str(width)+' compact/no overflow',not size['overflow'] and size['height']<=46)
   if portal['pages']>1:
    for i in range(portal['pages']):
     btn=page.locator('.pmt-tabs button').nth(i);await btn.click();tabCount+=1
     check(portal['name']+' tab '+str(i+1)+' selected',await btn.get_attribute('aria-current')=='page')
     bounds=await btn.evaluate('(e)=>{const a=e.getBoundingClientRect(),h=e.parentElement.getBoundingClientRect();return a.left>=h.left-1&&a.right<=h.right+1}')
     check(portal['name']+' selected tab stays visible',bounds)
   if portal['name'].startswith('CEO'):
    await page.locator('.pmt-tabs button').first.click();await page.set_viewport_size(dict(width=390,height=844))
    await page.screenshot(path=str(OUT/'ceo-after-390.png'))
    await page.locator('.pmt-period').click();await page.locator('.ed-period button').first.click()
    await page.wait_for_timeout(220)
    check('Month selection updates actual API date query',await page.locator('.ed-dates input').first.input_value()=='2026-10-01')
    await page.locator('.ed-dates input').first.fill('2026-10-02');await page.locator('.ed-dates input').last.fill('2026-10-20')
    async with page.expect_response(lambda r:'/analytics/' in r.url and 'from=2026-10-02' in r.url and 'to=2026-10-20' in r.url) as response:
     await page.locator('.ed-dates button').click()
    check('Custom period reaches analytics backend',(await response.value).status==200)
    await page.screenshot(path=str(OUT/'ceo-custom-period.png'))
    await page.locator('.ed-dates input').first.fill('2026-10-21');await page.locator('.ed-dates button').click()
    check('Invalid dates retain explicit validation',await page.locator('.pmt-panel .pd-error').is_visible())
    await page.locator('.pmt-period').click()
  ceo=next(x for x in manifest if x['name'].startswith('CEO'))
  for mobile in [True,False]:
   base='http://127.0.0.1:15175/m/' if mobile else 'http://127.0.0.1:5173/'
   await page.set_viewport_size(dict(width=390 if mobile else 1440,height=844 if mobile else 1000))
   await page.goto(base+'?portal='+ceo['id']);await ready(page)
   tabs='.pmt-tabs' if mobile else '.pd-pages'
   for reduced in ['no-preference','reduce']:
    await page.emulate_media(reduced_motion=reduced)
    trace=await page.evaluate("""async ({tabs,reduced})=>{
     const requests=[],durations=[],frames=[],longTasks=[];const original=window.fetch;
     window.fetch=(...a)=>{requests.push(String(a[0]));return original(...a)};
     const observer=new PerformanceObserver(l=>longTasks.push(...l.getEntries().map(e=>e.duration)));observer.observe({type:'longtask'});
     const buttons=[...document.querySelectorAll(tabs+' button')];let raf=0,last=performance.now(),running=true;
     const frame=t=>{frames.push(t-last);last=t;if(running)raf=requestAnimationFrame(frame)};raf=requestAnimationFrame(frame);
     let animated=false;
     for(const i of [1,2,3,4,5,0]){
      const t=performance.now();buttons[i].click();
      await new Promise(done=>requestAnimationFrame(()=>{durations.push(performance.now()-t);done()}));
      animated ||= document.querySelector('.pd-grid').getAnimations().some(a=>a.playState==='running');
      await new Promise(done=>setTimeout(done,210));
     }
     running=false;cancelAnimationFrame(raf);observer.disconnect();window.fetch=original;
     return {reduced,animated,durations,frames,longTasks,requests:requests.filter(x=>!x.includes('/activity')).length,selected:buttons[0].classList.contains('active')};
    }""",dict(tabs=tabs,reduced=reduced))
    trace['surface']='H5' if mobile else 'PC';samples.append(trace)
    check(trace['surface']+' '+reduced+' immediate final selection',trace['selected'])
    check(trace['surface']+' '+reduced+' respects motion setting',trace['animated']==(reduced=='no-preference'))
   await page.emulate_media(reduced_motion='no-preference')
   check(('H5' if mobile else 'PC')+' stable content after rapid switches',await page.locator('.pd-grid').count()==1)
  check('No browser runtime errors',not errors)
  await ctx.close();await browser.close()
 OUT.joinpath(os.environ.get('XHC_MOTION_REPORT','browser-results.json')).write_text(json.dumps(dict(checks=checks,samples=samples,errors=errors,tabCount=tabCount),ensure_ascii=False,indent=2),'utf-8')
if __name__=='__main__':asyncio.run(main())
