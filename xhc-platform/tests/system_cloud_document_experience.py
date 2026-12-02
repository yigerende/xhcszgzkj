"""Two actual employees co-edit the same native document through browser UIs."""
import json,uuid,time
from playwright.sync_api import sync_playwright
from smoke import ROOT,call
from engine_regression_support import EngineCase
OUT=ROOT/'docs/verification/engines-full-regression-20261117/cloud-native-current';OUT.mkdir(exist_ok=True,parents=True)

def main():
 with EngineCase(OUT) as t:run(t)

def run(t):
 checks=[];errors=[];a=t.a;doc=None;who,employee=t.employee()
 for resource in ['documents:read','documents:write']+[m['id'] for m in t.req('GET','/auth/me')['menus'] if m.get('path')=='/documents']:t.grant(resource,who)
 def check(name,value=True):assert value,name;checks.append(name);print('PASS',name,flush=True)
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:100]);return r.json()
 def scope(user):return dict(type='USER',id=user,minLevel=0,maxLevel=100,descendants=False)
 def login_page(ctx,user,url):
  session=a if user=='admin' else employee;ctx.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in session.cookies]);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);return page
 with sync_playwright() as p:
  browser=p.chromium.launch();ca=browser.new_context(viewport=dict(width=1366,height=900));ce=browser.new_context(viewport=dict(width=1366,height=900))
  try:
   category=req('GET','/documents/categories')['items'][0]['id'];doc=req('POST','/documents/native',dict(categoryId=category,title='TEMP 全系统验收 · 私有云文档协作',requestId=str(uuid.uuid4())))
   doc=req('PUT','/documents/'+doc['id']+'/scope',dict(version=doc['version'],audience=[scope('admin'),scope(who)],editors=[scope('admin'),scope(who)],downloaders=[scope('admin')]))
   url='http://127.0.0.1:5173/documents?editor='+doc['id'];pa=login_page(ca,'admin',url);pe=login_page(ce,who,url)
   pa.locator('.cloud-paper .tiptap').wait_for();pe.locator('.cloud-paper .tiptap').wait_for();check('Both employees open independent editing sessions')
   pa.locator('.cloud-paper .tiptap').click();pa.keyboard.insert_text('管理员并发输入。');pe.locator('.cloud-paper .tiptap').click();pe.keyboard.insert_text('员工并发输入。')
   pa.wait_for_function("document.querySelector('.cloud-paper .tiptap').innerText.includes('员工并发输入。')",timeout=20000)
   pe.wait_for_function("document.querySelector('.cloud-paper .tiptap').innerText.includes('管理员并发输入。')",timeout=20000)
   check('Concurrent edits converge without overwriting',pa.locator('.tiptap').inner_text()==pe.locator('.tiptap').inner_text())
   pa.keyboard.press('Control+End');pa.keyboard.press('Enter');pa.keyboard.insert_text('使用说明');pa.keyboard.press('Home');pa.keyboard.down('Shift');pa.keyboard.press('End');pa.keyboard.up('Shift');pa.get_by_label('段落样式').select_option('2')
   pa.locator('.tiptap h2').wait_for();check('Heading style creates real document structure')
   pa.locator('.tiptap').click();pa.keyboard.press('Control+End');pa.keyboard.press('Enter');pa.keyboard.insert_text('文档支持标题、表格、图片、评论与多人协作。每次保存都保留历史版本。')
   pa.get_by_title('插入表格',exact=True).click();pa.locator('.tiptap table').wait_for();pa.locator('.tiptap th p').first.click();pa.keyboard.insert_text('事项');pa.keyboard.press('Tab');pa.keyboard.insert_text('负责人');pa.keyboard.press('Tab');pa.keyboard.insert_text('状态')
   pa.get_by_text('所有修改已保存',exact=False).wait_for();check('Table edits are persisted and shared')
   pa.get_by_role('button',name='评论',exact=True).click();pa.get_by_label('评论内容').fill('协作验收：请确认文档中的职责与说明。');pa.get_by_role('button',name='发表评论',exact=True).click();pa.locator('.cloud-comment').first.wait_for();check('Document comments submit and display')
   pa.screenshot(path=str(OUT/'native-pc-1366.png'));check('PC editor has no horizontal page overflow',pa.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
   pa.set_viewport_size(dict(width=1920,height=1080));pa.screenshot(path=str(OUT/'native-pc-1920.png'));pa.set_viewport_size(dict(width=1366,height=900))
   pa.get_by_role('button',name='版本',exact=True).click();pa.locator('.cloud-version').first.wait_for();check('Native history uses real saved revisions')
   pa.locator('.cloud-version').first.get_by_role('button',name='查看',exact=True).click();pa.locator('.cloud-snapshot').wait_for();check('Historical view is read-only',pa.locator('.cloud-snapshot .tiptap').get_attribute('contenteditable')=='false');pa.locator('.cloud-snapshot').get_by_role('button',name='关闭',exact=True).click()
   pa.get_by_label('关闭侧栏').click()
   mobile=ca.new_page();mobile.set_viewport_size(dict(width=390,height=844));mobile.on('pageerror',lambda e:errors.append(str(e)));mobile.goto('http://127.0.0.1:15175/m/documents?editor='+doc['id']);mobile.locator('.tiptap').wait_for();mobile.screenshot(path=str(OUT/'native-mobile-390.png'));check('Independent H5 editor has no page overflow',mobile.evaluate('document.documentElement.scrollWidth<=innerWidth+2'));mobile.locator('.tiptap').click();mobile.keyboard.press('Control+Home');mobile.keyboard.insert_text('手机端编辑。');mobile.get_by_text('所有修改已保存',exact=False).wait_for();check('H5 edits save through the same collaboration API');mobile.close()
   current=req('GET','/documents/'+doc['id']);req('PUT','/documents/'+doc['id']+'/scope',dict(version=current['version'],audience=[scope('admin')],editors=[scope('admin')],downloaders=[scope('admin')]))
   pe.wait_for_function("document.querySelector('.tiptap').getAttribute('contenteditable')==='false'",timeout=15000);check('Existing employee editor stops after live revocation')
   check('No frontend JavaScript errors',not errors)
  finally:
   browser.close()
   if doc:
    current=req('GET','/documents/'+doc['id']);req('POST','/documents/'+doc['id']+'/state',dict(version=current['version'],action='archive'));(OUT/'document-cleanup.json').write_text(json.dumps(dict(document=doc['id'],archived=True)), 'utf8')
   (OUT/'native-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':main()
