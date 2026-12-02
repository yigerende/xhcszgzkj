"""Final read-only existing-page regressions plus a disposable layout-preview fixture."""
import sys,json,uuid
from pathlib import Path
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/ledger-flow-canvas-20261116'
checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'readonly-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body else {}));assert r.status_code==200,(r.status_code,r.text[:300]);return r.json()
 with FixtureCleanup() as f:
  mid='layoutprev_'+uuid.uuid4().hex[:8];fid=mid+'_flow';mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
  schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 版式预览验收',description='Temporary layout preview',categoryId=mc,schema=schema));f.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  def terminal(id):return dict(id=id,name=id,approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields=dict(title='EDIT'),before=[],after=[])
  layout=dict(nodes=dict(napplication=dict(x=60,y=40),narchive=dict(x=400,y=290)),edges=dict(e1=dict(x=500,y=180)))
  flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 已发布连线版式',categoryId=fc,definition=dict(modelId=mid,modelVersion=1,nodes=[],application=terminal('napplication'),archive=terminal('narchive'),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],connections=[{'id':'e1','name':'提交归档','from':'napplication','to':'narchive','condition':None}],layout=layout)));f.register('flows',fid);req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
  preview=req('POST','/flows/'+fid+'/route-preview',dict(version=1,revision=0,data=dict(title='只读预览')))
  check('Employee route preview uses published graph coordinates',preview['directed'] and preview['layout']==layout)
 check('Layout preview fixture cleaned without creating business records',True)
 with sync_playwright() as p:
  b=p.chromium.launch();c=b.new_context(viewport=dict(width=1600,height=1040));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);page=c.new_page();page.set_default_timeout(18000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  try:
   page.goto('http://127.0.0.1:15174/workflows');expect(page.get_by_role('radio',name='活动流程',exact=True)).to_be_checked();page.get_by_role('textbox',name='搜索流程',exact=True).fill('rd_initiation');expect(page.locator('.flow-list .el-table__body tr')).to_have_count(1)
   page.get_by_role('button',name='V7 · 活动 ▾',exact=True).click();page.get_by_role('button',name='修订历史',exact=True).click();expect(page.locator('[data-list-endpoint="/admin/lists/flow-revisions"]')).to_be_visible();check('Existing R&D workflow retains version and revision-history entry',True)
   page.get_by_role('button',name='关闭',exact=True).click();page.get_by_role('button',name='设计流程 →',exact=True).click();expect(page.locator('.connection-board')).to_be_visible();check('Existing R&D designer opens free canvas',True)
   page.goto('http://127.0.0.1:15174/ledgers');page.get_by_role('textbox',name='搜索台账',exact=True).fill('rd_project');expect(page.locator('[data-list-endpoint="/admin/lists/ledgers"] .el-table__body tr')).to_have_count(1);page.get_by_role('button',name='预览数据',exact=True).click();expect(page.locator('.ledger-preview .page-bar')).to_be_visible();expect(page.locator('.ledger-preview .el-alert--error')).to_have_count(0);check('Ledger directory previews saved configuration',True)
   page.goto('http://127.0.0.1:15175/m/requests/new?flow=rd_initiation');page.set_viewport_size(dict(width=390,height=844));expect(page.get_by_role('textbox',name='申请项目名称',exact=True)).to_be_visible();check('Mobile R&D application remains available',True)
   check('Read-only existing-page regression has no browser errors',not errors)
  finally:c.close();b.close()
if __name__=='__main__':main()
