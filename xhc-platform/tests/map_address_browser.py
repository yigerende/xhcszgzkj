"""Local production-build check. Public coordinates only; race failures are explicit simulations."""
import asyncio,json,uuid
from playwright.async_api import async_playwright,expect
from category_fixtures import category_id
from smoke import ROOT,credentials,login,call
from audit import sql
OUT=ROOT/'docs/verification/map-address'

async def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 OUT.mkdir(parents=True,exist_ok=True);a=login('admin');tag=uuid.uuid4().hex[:8];checks=[];errors=[]
 def req(method,path,body=None):
  r=call(a,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 def grant(id):
  path='/api/admin/access/resources/'+id;r=req('GET',path)
  req('PUT',path,{**r['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False),dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 mid='mapui_'+tag;fid='mapflow_'+tag
 schema=dict(titleField='title',columns=2,fields=[dict(key='title',label='业务主题',type='text',width=2,required=True,options=[]),dict(key='place',label='现场位置',type='location',width=2,required=False,options=[])])
 req('POST','/api/admin/models',dict(categoryId=category_id('models'),id=mid,name='定位地址验收 '+tag,description='公开示例坐标，非真实人员位置',schema=schema))
 req('POST','/api/admin/models/'+mid+'/publish',dict(version=1))
 for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op)
 definition=dict(modelId=mid,modelVersion=1,nodes=[dict(id='nreview',name='审批',approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields={'title':'READ','place':'READ'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='地点地址验收 '+tag,definition=definition))
 req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=1));grant('flow:'+fid+':start')
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  async def sign(port,user,mobile=False):
   ctx=await browser.new_context(viewport=dict(width=390 if mobile else 1366,height=844 if mobile else 900),permissions=['geolocation'],geolocation=dict(latitude=39.9087,longitude=116.3975,accuracy=15))
   page=await ctx.new_page();page.set_default_timeout(15000);page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(f'http://127.0.0.1:{port}'+('/m/' if mobile else '/'))
   await page.locator('#username').fill(user);await page.locator('#password').fill(credentials[user]);await page.locator('button[type=submit]').click();await page.locator('#username').wait_for(state='hidden');return page
  async def capture(page,name):
   await page.screenshot(path=str(OUT/name),animations='disabled');assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),name+' overflow'
  try:
   admin=await sign(15177,'admin');await admin.goto('http://127.0.0.1:15177/integrations')
   card=admin.get_by_label('高德地图地址解析',exact=True);await expect(card.locator('#amap-web-key')).to_have_value('')
   await expect(card.locator('.map-state')).to_have_text('已启用')
   await card.get_by_role('button',name='测试已保存配置',exact=True).click();await card.get_by_text('连接测试通过',exact=True).wait_for()
   await capture(admin,'settings-1366.png');await admin.set_viewport_size(dict(width=1920,height=1080));await capture(admin,'settings-1920.png')
   checks.append('Admin settings: encrypted key never returned, enabled, real provider test succeeds, 1366/1920 layout')
   for mobile,port in [(False,15176),(True,15178)]:
    page=await sign(port,'employee',mobile);url=f'http://127.0.0.1:{port}'+('/m' if mobile else '')
    await page.goto(url+'/requests/new');await page.get_by_label('审批流程').select_option(fid)
    title=page.get_by_label('业务主题',exact=True);address=page.get_by_label('现场位置地点地址',exact=True);locate=page.get_by_role('button',name='获取现场位置',exact=True)
    await title.fill('地点地址测试 '+tag)
    async with page.expect_response(lambda r:r.url.endswith('/api/location/reverse')) as response:await locate.click()
    actual=await response.value;assert actual.status==200,(actual.status,await actual.text());result=await actual.json();assert '北京' in result['address']
    await expect(address).to_have_value(result['address']);await page.locator('.location-field').scroll_into_view_if_needed();await capture(page,'location-'+('390' if mobile else '1366')+'.png')
    async with page.expect_response(lambda r:'/api/models/'+mid+'/records' in r.url and r.request.method=='POST') as saved:await page.get_by_role('button',name='暂存草稿',exact=True).click()
    record=await (await saved.value).json();point=record['data']['place'];assert point['address']==result['address'] and point['latitude']==39.9087 and point['longitude']==116.3975
    checks.append(('H5' if mobile else 'PC')+' real provider address rendered and persisted with original WGS84 coordinates')
    await page.locator('.start-success').wait_for()
    if mobile:continue
    # Retain the actual verified provider response for deterministic race simulation.
    mode='delay';started=asyncio.Event();done=asyncio.Event()
    async def delayed(route):
     started.set();await asyncio.sleep(.8)
     try:await route.fulfill(status=503 if mode=='failure' else 200,content_type='application/json',body=json.dumps({'message':'模拟地图暂不可用，已保留坐标'} if mode=='failure' else result,ensure_ascii=False))
     finally:done.set()
    await page.route('**/api/location/reverse',delayed)
    await page.goto(url+'/requests/new');await page.get_by_label('审批流程').select_option(fid);await title.fill('立即保存等待地址 '+tag)
    await locate.click();await asyncio.wait_for(started.wait(),5)
    async with page.expect_response(lambda r:'/api/models/'+mid+'/records' in r.url and r.request.method=='POST') as saved:await page.get_by_role('button',name='暂存草稿',exact=True).click()
    record=await (await saved.value).json();assert record['data']['place']['address']==result['address']
    await page.locator('.start-success').wait_for();checks.append('Immediate save waits for the in-flight address response')
    started.clear();done.clear();await locate.click();await asyncio.wait_for(started.wait(),5);await page.locator('.location-field').get_by_role('button',name='清除',exact=True).click();await asyncio.wait_for(done.wait(),5);await expect(page.locator('.location-detail')).to_have_count(0)
    checks.append('Late response cannot resurrect a cleared location')
    started.clear();done.clear();await locate.click();await asyncio.wait_for(started.wait(),5);await address.fill('手工补充的公开测试地点');await asyncio.wait_for(done.wait(),5);await expect(address).to_have_value('手工补充的公开测试地点')
    checks.append('Late response cannot overwrite a manually entered address')
    mode='failure';started.clear();done.clear();await locate.click();await asyncio.wait_for(done.wait(),5);await expect(page.locator('.location-error')).to_contain_text('模拟地图暂不可用');await expect(address).to_have_value('');await expect(page.locator('.location-detail')).to_contain_text('39.908700, 116.397500')
    mode='delay';started.clear();done.clear();await page.locator('.location-field').get_by_role('button',name='获取地址',exact=True).click();await expect(address).to_have_value(result['address']);await page.unroute('**/api/location/reverse',delayed)
    checks.append('Simulated provider failure preserves coordinates; retry fills address without requesting a new position')
   assert not errors,errors
  finally:
   (OUT/'browser.json').write_text(json.dumps(dict(checks=checks,pageErrors=errors,fixture=dict(model=mid,flow=fid),locationSource='public example coordinates, browser geolocation simulated',raceResponses='explicitly simulated after a real provider response'),ensure_ascii=False,indent=2),encoding='utf-8');await browser.close()
 print(json.dumps(dict(checks=checks,pageErrors=errors),ensure_ascii=False))
if __name__=='__main__':asyncio.run(main())
