"""Production-build PC/H5 script events and actual QuickJS worker isolation."""
import asyncio,json,re
from playwright.async_api import async_playwright
from smoke import ROOT,credentials

OUT=ROOT/'docs/verification/engine-enhancement';checks=[];errors=[]
fixture=json.loads((ROOT/'.local/engine-extension-fixture.json').read_text(encoding='utf-8'))
async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(headless=True)
        async def sign(port,user,mobile=False):
            ctx=await browser.new_context(viewport={'width':390 if mobile else 1366,'height':844 if mobile else 768});page=await ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'));await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user]);await page.locator('button[type=submit]').click();await page.wait_for_url(lambda u:'/login' not in str(u));await page.locator('#username').wait_for(state='hidden');return page
        try:
            page=await sign(15176,'employee');worker='/assets/'+next((ROOT/'dist/portal/assets').glob('form-script.worker-*.js')).name
            async def sandbox(code):
                return await page.evaluate('''({url,code})=>new Promise((resolve,reject)=>{const w=new Worker(url,{type:'module'});const t=setTimeout(()=>{w.terminate();reject(new Error('worker did not terminate'))},7000);w.onmessage=e=>{clearTimeout(t);w.terminate();resolve(e.data)};w.onerror=e=>{clearTimeout(t);w.terminate();reject(new Error(e.message))};w.postMessage({code,data:{title:'test'},event:'LOAD',context:{}})})''',{'url':worker,'code':code})
            normal=await sandbox('sdk.setValue("title", "changed");sdk.notify("ready");');assert normal['ok'] and normal['commands'][0]['value']=='changed';checks.append('QuickJS SDK returns bounded commands')
            for code in ['sdk.log(typeof document+":"+typeof window+":"+typeof fetch+":"+typeof process+":"+typeof require)','sdk.log(({}).constructor.constructor("return typeof fetch")())']:
                r=await sandbox(code);assert r['ok'] and all(part=='undefined' for part in r['commands'][0]['message'].split(':'));checks.append('guest has no browser, network, process or host eval escape')
            r=await sandbox('while(true){}');assert not r['ok'] and r['timeout'];checks.append('infinite loop interrupted')
            r=await sandbox('for(let i=0;i<101;i++)sdk.log(i)');assert not r['ok'];checks.append('SDK call budget enforced')
            r=await sandbox('let a=[];while(true)a.push(new Array(10000).fill("memory"));');assert not r['ok'];checks.append('unbounded allocation terminated')
            await page.goto('http://127.0.0.1:15176/records');await page.get_by_role('button',name=re.compile('事件验收 '+fixture['tag'])).click();await page.get_by_role('button',name='新增记录',exact=True).click();await page.get_by_text('事件已就绪',exact=True).wait_for(timeout=10000)
            await page.get_by_role('textbox',name='验收标题',exact=True).fill('PC脚本验收');await page.wait_for_function("document.querySelector('input[aria-label=业务说明]')?.value==='脚本带出：PC脚本验收'")
            await page.screenshot(path=str(OUT/'script-runtime-pc.png'),full_page=False,animations='disabled');checks.append('PC LOAD and CHANGE populate actual field')
            await page.get_by_role('button',name='保存记录',exact=True).click();await page.get_by_role('dialog').wait_for(state='hidden');checks.append('PC BEFORE_SAVE and business save succeed')
            mobile=await sign(15178,'employee',True);await mobile.goto('http://127.0.0.1:15178/m/records');await mobile.get_by_label('选择业务模型').select_option(fixture['model']);await mobile.get_by_role('button',name='新增记录',exact=True).click();await mobile.get_by_text('事件已就绪',exact=True).wait_for(timeout=10000)
            await mobile.get_by_role('textbox',name='验收标题',exact=True).fill('手机脚本验收');await mobile.wait_for_function("document.querySelector('input[aria-label=业务说明]')?.value==='脚本带出：手机脚本验收'");assert await mobile.evaluate('document.documentElement.scrollWidth<=innerWidth+2');await mobile.screenshot(path=str(OUT/'script-runtime-h5.png'),full_page=False,animations='disabled');checks.append('H5 independent client runs same scripts without overflow')
            await mobile.get_by_role('button',name='保存记录',exact=True).click();await mobile.get_by_role('heading',name='业务台账',exact=True).wait_for();checks.append('H5 BEFORE_SAVE business operation succeeds')
            admin=await sign(15177,'admin');await admin.goto('http://127.0.0.1:15177/models');row=admin.get_by_role('row').filter(has_text='事件验收 '+fixture['tag']);await row.get_by_role('button',name='进入设计').click();await admin.get_by_role('button',name='表单联动',exact=True).click();await admin.get_by_role('tab',name='事件与脚本',exact=True).click();await admin.get_by_role('button',name='编辑',exact=True).first.click();await admin.get_by_label('JavaScript 脚本').wait_for();await admin.screenshot(path=str(OUT/'script-studio-admin.png'),full_page=False,animations='disabled');checks.append('admin script workbench opens actual published configuration')
            assert not errors,errors;checks.append('no browser page errors')
        finally:
            (OUT/'extensions-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
    print(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
