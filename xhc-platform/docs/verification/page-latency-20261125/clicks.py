"""Measure trusted clicks to a visible, loaded control using the normal UI."""
from measure import BASE,context,instrument,login,write
from playwright.sync_api import sync_playwright
results=[]
def record(p,surface,label,trigger,ready):
 trigger.wait_for(state='visible',timeout=6500)
 p.evaluate("""()=>{window.measureClick=0;document.addEventListener('click',()=>window.measureClick=performance.now(),{capture:true,once:true})}""")
 trigger.click(timeout=6500)
 ready.wait_for(state='visible',timeout=10000)
 ms=p.evaluate("()=>new Promise(cb=>requestAnimationFrame(()=>requestAnimationFrame(()=>cb(Math.round(performance.now()-window.measureClick)))))")
 results.append(dict(surface=surface,label=label,ms=ms))
def run(b,s,kind):
 c=context(b,s,kind=='H5');p=c.new_page();instrument(p)
 p.set_default_timeout(6500)
 try:
  if kind=='后台':
   for path,name,end,button,view,back in [
    ('/models','建模','models','进入设计','.studio-tabs button','返回模型列表'),
    ('/workflows','流程','flows','设计流程','.wfd-designer .wfd-title h1 span','返回流程列表')]:
    for i in range(4):
     p.goto(BASE[kind]+path)
     p.locator('[data-list-endpoint="/admin/lists/'+end+'"][aria-busy="false"]').wait_for()
     record(p,kind,name+'设计器',p.get_by_role('button',name=button).first,p.locator(view).first if end=='models' else p.locator(view).filter(has_text='V').first)
     p.get_by_role('button',name=back).click()
  elif kind=='PC':
   p.goto(BASE[kind]+'/crm/customers')
   p.locator('.crm-table-wrap[aria-busy="false"]').wait_for()
   for j in range(8):
    section=['contacts','customers'][j%2];path='/crm/'+section
    link=p.locator('a[href="'+path+'"]:visible').first
    if not link.count():p.get_by_role('button',name='客户资源',exact=True).click()
    with p.expect_response(lambda r:'/api/crm/records/'+section+'?' in r.url and r.status==200) as business:
     # Wait for UI and matching response together, then confirm the data table is usable again.
     trig=p.locator('a[href="'+path+'"]:visible').first
     trig.wait_for()
     p.evaluate("()=>document.addEventListener('click',()=>window.measureClick=performance.now(),{capture:true,once:true})")
     trig.click()
    business.value.finished()
    p.wait_for_url('**'+path)
    p.locator('.crm-table-wrap[aria-busy="false"]').wait_for()
    ms=p.evaluate("()=>new Promise(cb=>requestAnimationFrame(()=>requestAnimationFrame(()=>cb(Math.round(performance.now()-window.measureClick)))))")
    results.append(dict(surface=kind,label='客户/联系人列表',ms=ms))
  else:
   for i in range(6):
    p.goto(BASE[kind]+'/applications')
    link=p.locator('a[href$="/modules/crm"]:visible').first
    record(p,kind,'客户管理工作台',link,p.get_by_text('我的经营概览',exact=True).first)
    p.wait_for_function("()=>!document.querySelector('.m-main').innerText.includes('读取中') && !window.perfFetch.count",timeout=10000)
    results[-1]['ms']=p.evaluate("()=>Math.round(performance.now()-window.measureClick)")
  ev=p.evaluate("window.lab.events")
  write('events-'+kind+'.json',ev)
 except Exception as exc:
  results.append(dict(surface=kind,error=str(exc)[:210]))
 finally:c.close();write('clicks.json',results);print(kind,results[-1],flush=True)
if __name__=='__main__':
 s=login('admin')
 with sync_playwright() as w:
  b=w.chromium.launch()
  for k in ('PC','后台','H5'):run(b,s,k)
  b.close()

