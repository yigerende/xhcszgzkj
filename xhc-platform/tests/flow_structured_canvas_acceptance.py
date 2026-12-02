"""Structured branch compatibility and palette drag checks; disposable fixtures only."""
import json,uuid
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/ledger-flow-canvas-20261116'
checks=[]
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)))
    (OUT/'structured-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name
def main():
    a=login('admin');f=FixtureCleanup();mid='structured_'+uuid.uuid4().hex[:8]
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body else {}));assert r.status_code==200,(r.status_code,r.text[:400]);return r.json()
    try:
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
        schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
        m=req('POST','/admin/models',dict(id=mid,name='TEMP 分支画布验收',description='Temporary acceptance',categoryId=mc,schema=schema));f.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
        def node(id):return dict(id=id,name=id,approver=dict(type='USER',id='admin',includeDescendants=False),condition=None,fields=dict(title='READ'),before=[],after=[])
        serial=dict(modelId=mid,modelVersion=1,nodes=[node('nfirst')],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
        parallel={**cp(serial),'nodes':[node('nfirst'),node('nsecond')],'routing':[dict(id='gparallel',type='PARALLEL',branches=[dict(id='bfirst',name='技术评审',conditions=[],match='ALL',default=False,steps=[dict(node='nfirst')]),dict(id='bsecond',name='业务评审',conditions=[],match='ALL',default=False,steps=[dict(node='nsecond')])])]}
        for suffix,d in [('serial',serial),('parallel',parallel)]:
            fid=mid+'_'+suffix;req('POST','/admin/flow-designs',dict(id=fid,name='TEMP '+suffix,categoryId=fc,definition=d));f.register('flows',fid)
        with sync_playwright() as pw:
            b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1600,height=1100));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(18000)
            errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
            try:
                p.goto('http://127.0.0.1:15174/workflows?flow='+mid+'_serial')
                p.get_by_role('button',name='启用自由连线',exact=True).click();p.get_by_role('button',name='转换',exact=True).click()
                expect(p.locator('.connections-editor')).to_be_visible()
                with p.expect_response(lambda r:'/api/admin/flow-designs/'+mid+'_serial' in r.url and r.request.method=='PUT'):p.get_by_role('button',name='保存草稿',exact=True).click()
                d=req('GET','/admin/flow-designs/'+mid+'_serial')['definition']
                check('Serial conversion preserves node policies and execution order','routing' not in d and d['nodes']==serial['nodes'] and [(x['from'],x['to']) for x in d['connections']]==[('napplication','nfirst'),('nfirst','narchive')])
                p.get_by_role('button',name='＋ 审批',exact=True).drag_to(p.locator('.connection-board'),target_position=dict(x=560,y=260))
                expect(p.locator('[data-graph-node]')).to_have_count(4)
                check('Palette supports dropping a new node directly on canvas',True)
                p.get_by_role('button',name='删除所选节点',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(3)
                p.on('dialog',lambda dialog:dialog.accept())
                p.goto('http://127.0.0.1:15174/workflows?flow='+mid+'_parallel')
                expect(p.locator('[data-graph-node="gparallel"]')).to_be_visible()
                expect(p.get_by_role('button',name='启用自由连线',exact=True)).to_have_count(0)
                n=p.locator('[data-graph-node="nfirst"]');n.focus();n.press('ArrowRight')
                with p.expect_response(lambda r:'/api/admin/flow-designs/'+mid+'_parallel' in r.url and r.request.method=='PUT'):p.get_by_role('button',name='保存草稿',exact=True).click()
                d=req('GET','/admin/flow-designs/'+mid+'_parallel')['definition']
                check('Parallel graph positioning preserves split and join semantics',d['routing']==parallel['routing'] and d['nodes']==parallel['nodes'] and 'connections' not in d and 'nfirst' in d['layout']['nodes'])
                p.get_by_role('button',name='流程编排',exact=True).click();expect(p.locator('[data-graph-node="gparallel"]')).to_be_visible()
                check('Branch editing remains in the unified canvas',True)
                check('Structured canvas has no uncaught errors',not errors)
                p.goto('http://127.0.0.1:15174/workflows');expect(p.get_by_role('radio',name='活动流程',exact=True)).to_be_checked()
                active=req('GET','/admin/lists/flows?status=ACTIVE&pageSize=1000');draft=req('GET','/admin/lists/flows?status=DRAFT&pageSize=1000')
                check('Active and draft lists are filtered by backend',all(x['published_version'] for x in active['items']) and all(not x['published_version'] for x in draft['items']))
            finally:c.close();b.close()
    finally:f.cleanup();check('Structured canvas temporary configurations cleaned',True)
if __name__=='__main__':main()
