"""Inspect real local ONLYOFFICE editor integration without company content."""
import json,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
from smoke import ROOT,login,call,credentials
OUT=ROOT/'docs/verification/cloud-documents';OUT.mkdir(parents=True,exist_ok=True)
a=login('admin');category=call(a,'GET','/api/documents/categories').json()['items'][0]['id']
fixture=ROOT/'.local/cloud-office-fixtures.json'
if fixture.exists():docs=json.loads(fixture.read_text('utf8'))
else:
 docs={}
 for kind in ['docx','xlsx','pptx']:
  r=call(a,'POST','/api/documents/office/create',json={'categoryId':category,'title':'Office 实际编辑验收 '+kind,'type':kind,'requestId':str(uuid.uuid4())});assert r.status_code==200
  docs[kind]=r.json()['id']
 fixture.write_text(json.dumps(docs),'utf8')
with sync_playwright() as p:
 b=p.chromium.launch();page=b.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)[:150]))
 page.goto('http://127.0.0.1:5173/documents?editor='+docs['docx']);page.locator('#username').fill('admin');page.locator('#password').fill(credentials['admin']);page.locator('button[type=submit]').click()
 page.locator('.office-frame iframe').wait_for(timeout=25000);page.get_by_text('在线编辑已就绪',exact=True).wait_for(timeout=30000);page.screenshot(path=str(OUT/'office-word-initial.png'))
 print('App status',page.locator('.office-status').inner_text());print('Alerts',page.locator('.cloud-alert').all_text_contents());print('Frames',len(page.frames))
 for f in page.frames[1:]:
  try:print('FRAME CONTENT',f.locator('body').inner_text(timeout=2000)[:4500])
  except Exception:pass
 print('JS errors',errors);b.close()
