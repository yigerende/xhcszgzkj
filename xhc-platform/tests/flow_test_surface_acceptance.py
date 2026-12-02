"""Read-only actual workflow preview and mobile rendering smoke."""
import json
from smoke import ROOT,login
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-test-workbench-20261117'
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

a=login('admin')
with sync_playwright() as pw:
 browser=pw.chromium.launch();c=browser.new_context(viewport=dict(width=1536,height=960),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(20000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 try:
  p.goto('http://127.0.0.1:15174/workflows?flow=rd_initiation');expect(p.locator('.bound-model-preview')).to_be_visible();p.screenshot(path=str(OUT/'real-designer.png'));check('Real R&D designer displays bound model',True)
  p.goto('http://127.0.0.1:15174/workflows?view=flow-preview&flow=rd_initiation&source=active');expect(p.locator('.model-input-grid')).to_be_visible();expect(p.get_by_role('button',name='提交审批',exact=True)).to_be_disabled();p.screenshot(path=str(OUT/'real-preview.png'));check('Published workflow uses full real document surface',True)
  p.get_by_role('button',name='手机预览',exact=True).click();expect(p.locator('.flow-document-preview.phone')).to_be_visible();p.screenshot(path=str(OUT/'real-preview-mobile.png'))
  check('Mobile preview keeps document within phone width',p.locator('.flow-document-preview').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'))
  check('Preview has no basic/business form tabs',p.locator('.form-group-tabs').count()==0)
  check('No runtime errors in real preview',not errors)
 finally:c.close();browser.close()
(OUT/'surfaces.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
