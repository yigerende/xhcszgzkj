"""Real ONLYOFFICE canvas edits, signed callbacks and downloaded OOXML content."""
import io,json,time,uuid,zipfile,re,xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
from smoke import ROOT,login,call,credentials
from audit import sql,literal
OUT=ROOT/'docs/verification/cloud-documents'

def main():
 a=login('admin');category=call(a,'GET','/api/documents/categories').json()['items'][0]['id'];created=[];checks=[];errors=[]
 def check(name,ok=True):assert ok,name;checks.append(name);print('PASS',name,flush=True)
 def content(id,kind):
  r=call(a,'GET','/api/documents/'+id+'/content?download=true');assert r.status_code==200
  with zipfile.ZipFile(io.BytesIO(r.content)) as z:
   paths=['word/document.xml'] if kind=='docx' else [n for n in z.namelist() if n.startswith('xl/') and n.endswith('.xml')] if kind=='xlsx' else [n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
   return '\n'.join(''.join(ET.fromstring(z.read(n)).itertext()) for n in paths)
 with sync_playwright() as p:
  browser=p.chromium.launch();page=browser.new_page(viewport={'width':1600,'height':1000});page.set_default_timeout(30000);page.on('pageerror',lambda e:errors.append(str(e)[:200]))
  try:
   for kind in ['docx','xlsx','pptx']:
    marker='XHC VERIFIED '+kind.upper()+' '+uuid.uuid4().hex[:6]
    d=call(a,'POST','/api/documents/office/create',json={'categoryId':category,'title':'Office 浏览器验收 '+kind,'type':kind,'requestId':str(uuid.uuid4())}).json();id=d['id'];created.append(id)
    page.close();page=browser.new_page(viewport={'width':1600,'height':1000});page.context.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);page.on('pageerror',lambda e:errors.append(str(e)[:200]))
    page.goto('http://127.0.0.1:5173/documents?editor='+id)
    if page.locator('#username').count():page.locator('#username').fill('admin');page.locator('#password').fill(credentials['admin']);page.locator('button[type=submit]').click()
    page.get_by_text('在线编辑已就绪',exact=True).wait_for(timeout=60000);frame=page.frames[1]
    if kind=='docx':
     page.mouse.click(530,490);page.keyboard.press('Control+Home');page.keyboard.type(marker,delay=80)
    elif kind=='xlsx':
     grid=frame.locator('#ws-canvas');grid.wait_for();box=grid.bounding_box();page.mouse.click(box['x']+65,box['y']+32);page.keyboard.type(marker,delay=80);page.keyboard.press('Enter')
    else:
     frame.get_by_role('button',name='文本框',exact=True).first.click();frame.get_by_text('插入水平文本框',exact=True).first.click();page.mouse.move(675,465);page.mouse.down();page.mouse.move(1150,570,steps=12);page.mouse.up();page.keyboard.type(marker,delay=80);page.keyboard.press('Escape')
    page.get_by_role('button',name='保存到系统',exact=True).click()
    deadline=time.monotonic()+45;saved=False
    while time.monotonic()<deadline:
     if marker in content(id,kind):saved=True;break
     page.wait_for_timeout(1500)
    check(kind+' browser edit persisted in real downloaded OOXML',saved)
    from playwright.sync_api import expect
    expect(page.get_by_role('button',name='发布当前版本',exact=True)).to_be_enabled(timeout=20000)
    check(kind+' save receipt confirms current editing generation')
    page.screenshot(path=str(OUT/('office-'+kind+'-saved.png')))
    check(kind+' no outer horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
    detail=call(a,'GET','/api/documents/'+id).json();check(kind+' callback created immutable revision',detail['revision']>=2)
    if kind=='docx':
     save_route=re.compile(r'.*/api/documents/office/[^/]+/force-save$')
     page.route(save_route,lambda route:route.abort())
     page.mouse.click(555,495);page.keyboard.press('Control+End');page.keyboard.type(' UNSAVED GUARD',delay=40)
     dialogs=[]
     def dismiss(dialog):dialogs.append(dialog.message);dialog.dismiss()
     page.once('dialog',dismiss)
     with page.expect_event('dialog',timeout=10000):page.get_by_label('返回文档中心',exact=True).click()
     check('Same-route back button protects unsaved Office content',bool(dialogs) and '?editor='+id in page.url)
     page.unroute(save_route)
     page.get_by_role('button',name='保存到系统',exact=True).click()
     deadline=time.monotonic()+45
     while time.monotonic()<deadline:
      if 'UNSAVED GUARD' in content(id,kind):break
      page.wait_for_timeout(1000)
     check('Retry after a save interruption preserves new content','UNSAVED GUARD' in content(id,kind))
     detail=call(a,'GET','/api/documents/'+id).json()
    # Archive invalidates the UI and also issues an authenticated remote drop command.
    check(kind+' archive accepted',call(a,'POST','/api/documents/'+id+'/state',json={'version':detail['version'],'action':'archive'}).status_code==200)
    page.get_by_text('编辑已停止',exact=True).wait_for(timeout=20000)
    deadline=time.monotonic()+25
    while time.monotonic()<deadline:
     if sql("SELECT count(*) FROM document_office_session WHERE document_id="+literal(id)+" AND disconnected_at IS NOT NULL")!='0':break
     page.wait_for_timeout(1000)
    check(kind+' remote session drop confirmed',sql("SELECT count(*) FROM document_office_session WHERE document_id="+literal(id)+" AND disconnected_at IS NOT NULL")!='0')
   check('No platform JavaScript errors',not errors)
  except Exception:
   page.screenshot(path=str(ROOT/'.local/office-browser-failure.png'));raise
  finally:
   browser.close()
   for id in created:
    d=call(a,'GET','/api/documents/'+id)
    if d.status_code==200 and not d.json()['archived']:call(a,'POST','/api/documents/'+id+'/state',json={'version':d.json()['version'],'action':'archive'})
   (OUT/'office-browser.json').write_text(json.dumps({'checks':checks,'errors':errors,'fixtures':created},ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':main()
