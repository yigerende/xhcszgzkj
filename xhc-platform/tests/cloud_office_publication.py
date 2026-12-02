"""Real Office reader/editor isolation and mobile viewer, without shared policy mutation."""
import io,json,time,uuid,zipfile,xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
from smoke import ROOT,login,call,credentials
OUT=ROOT/'docs/verification/cloud-documents'

def main():
 a=login('admin');e=login('employee');checks=[];doc=None
 def check(name,ok=True):assert ok,name;checks.append(name);print('PASS',name,flush=True)
 def request(session,method,path,body=None):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(method,path,r.status_code);return r.json()
 def text(session,id):
  r=call(session,'GET','/api/documents/'+id+'/content?download=true');assert r.status_code==200
  with zipfile.ZipFile(io.BytesIO(r.content)) as z:return ''.join(ET.fromstring(z.read('word/document.xml')).itertext())
 def wait_saved(page,id,marker):
  page.get_by_role('button',name='保存到系统',exact=True).click();end=time.monotonic()+50
  while time.monotonic()<end:
   if marker in text(a,id):return
   page.wait_for_timeout(1000)
  raise AssertionError('Office saved file marker missing')
 with sync_playwright() as p:
  browser=p.chromium.launch();ca=browser.new_context(viewport={'width':1600,'height':1000});ce=browser.new_context(viewport={'width':1600,'height':1000});pa=ca.new_page();pe=ce.new_page()
  def open(page,url,user):
   page.goto(url)
   if page.locator('#username').count():page.locator('#username').fill(user);page.locator('#password').fill(credentials[user]);page.locator('button[type=submit]').click()
  try:
   category=request(a,'GET','/documents/categories')['items'][0]['id'];doc=request(a,'POST','/documents/office/create',{'categoryId':category,'title':'Office 发布隔离验收','type':'docx','requestId':str(uuid.uuid4())});id=doc['id'];url='http://127.0.0.1:5173/documents?editor='+id
   open(pa,url,'admin');pa.get_by_text('在线编辑已就绪',exact=True).wait_for(timeout=60000);pa.mouse.click(530,490);pa.keyboard.type('PUBLISHED BASELINE',delay=70);wait_saved(pa,id,'PUBLISHED BASELINE')
   d=request(a,'GET','/documents/'+id);d=request(a,'POST','/documents/'+id+'/publish',{'version':d['version']})
   all=[{'type':'ALL','id':'*','minLevel':0,'maxLevel':100,'descendants':False}];owner=[{'type':'USER','id':'admin','minLevel':0,'maxLevel':100,'descendants':False}]
   d=request(a,'PUT','/documents/'+id+'/scope',{'version':d['version'],'audience':all,'editors':owner,'downloaders':all})
   pa.reload();pa.get_by_text('在线编辑已就绪',exact=True).wait_for(timeout=60000)
   editor=request(a,'POST','/documents/office/'+id+'/session',{});reader=request(e,'POST','/documents/office/'+id+'/session',{})
   check('Reader and draft editor use different remote keys',editor['config']['document']['key']!=reader['config']['document']['key'])
   check('Reader session cannot edit',not reader['canEdit'] and not reader['config']['document']['permissions']['edit'])
   pa.mouse.click(560,495);pa.keyboard.press('Control+End');pa.keyboard.type(' UNPUBLISHED INTERNAL',delay=70);wait_saved(pa,id,'UNPUBLISHED INTERNAL')
   check('Reader download remains on published version','PUBLISHED BASELINE' in text(e,id) and 'UNPUBLISHED INTERNAL' not in text(e,id))
   open(pe,url,'employee');pe.get_by_text('在线查看已就绪',exact=True).wait_for(timeout=60000);check('Real employee Office reader opens without edit controls',pe.get_by_role('button',name='保存到系统',exact=True).count()==0)
   pe.screenshot(path=str(OUT/'office-published-reader.png'))
   mobile=ce.new_page();mobile.set_viewport_size({'width':390,'height':844});mobile.goto('http://127.0.0.1:15175/m/documents?editor='+id);mobile.get_by_text('在线查看已就绪',exact=True).wait_for(timeout=60000)
   mobile.frames[1].locator('.loadmask:visible').wait_for(state='hidden',timeout=30000);check('H5 opens actual Office viewer',mobile.locator('.office-frame iframe').count()==1);check('H5 Office outer page has no horizontal overflow',mobile.evaluate('document.documentElement.scrollWidth<=innerWidth+2'));mobile.screenshot(path=str(OUT/'office-mobile-viewer.png'))
   d=request(a,'GET','/documents/'+id);request(a,'PUT','/documents/'+id+'/scope',{'version':d['version'],'audience':owner,'editors':owner,'downloaders':owner})
   pe.get_by_text('编辑已停止',exact=True).wait_for(timeout=20000);check('Previously authorized reader closes after revocation')
  finally:
   browser.close()
   if doc:
    d=request(a,'GET','/documents/'+doc['id']);request(a,'POST','/documents/'+doc['id']+'/state',{'version':d['version'],'action':'archive'})
   (OUT/'office-publication.json').write_text(json.dumps({'checks':checks},ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':main()
