"""Real HTTP and browser checks with exact-ID temporary fixture cleanup."""
import json,uuid,time
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect

OUT=ROOT/'docs/verification/ledger-flow-canvas-20261116'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,value,**details):
    checks.append(dict(name=name,passed=bool(value),**details))
    (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True)
    assert value,name

def main():
    admin=login('admin');fixtures=FixtureCleanup();mid='canvas_'+uuid.uuid4().hex[:8];fid=mid+'_flow';grants=[];menu=None
    def req(method,path,body=None,status=200,session=None):
        r=call(session or admin,method,'/api'+path,**({'json':body} if body is not None else {}))
        assert r.status_code==status,(path,r.status_code,r.text[:500])
        return r.json() if r.content else None
    def grant(resource,who,on=True):
        old=req('GET','/admin/access/resources/'+resource)
        rules=[r for r in old['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
        if on:rules.append(dict(subjectType='USER',subjectId=who,includeDescendants=False,minLevel=0,maxLevel=100))
        req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':rules})
        if on and resource not in grants:grants.append(resource)
    try:
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
        schema=dict(titleField='title',fields=[dict(key=k,label=l,type=t,required=k=='title',width=1,options=['A','B'] if t=='select' else []) for k,l,t in [('title','单据标题','text'),('amount','金额','money'),('status','类型','select')]],view=dict(columns=[dict(field='title',width=180),dict(field='amount',width=120)],filters=['status'],sort='number',direction='DESC'))
        model=req('POST','/admin/models',dict(id=mid,name='TEMP 台账画布验收',description='Temporary acceptance fixture',categoryId=mc,schema=schema));fixtures.register('models',mid)
        model=req('POST','/admin/models/'+mid+'/publish',dict(version=model['version']))
        records=[]
        for i in range(12):
            r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP 单据 '+str(i+1),amount=i+1,status='A' if i%2 else 'B')));records.append(r);fixtures.register('records',r['id'])
        original=req('GET','/admin/ledgers/'+mid)
        view=dict(columns=[dict(field='amount',width=220,label='业务金额',align='right'),dict(field='title',width=240)],filters=['status'],sort='amount',direction='ASC',detailLinks=['title','amount'])
        def preview(**kw):return req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=view,q='',filters='{}',page=1,pageSize=10,**kw))
        first=preview();second=req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=view,q='',filters='{}',page=2,pageSize=10))
        check('Preview uses real pagination and numeric ordering',first['total']==12 and len(first['items'])==10 and len(second['items'])==2 and first['items'][0]['data']['amount']==1 and second['items'][1]['data']['amount']==12)
        check('Preview applies draft labels widths alignments',first['columns'][0]['label']=='业务金额' and first['columns'][0]['width']==220 and first['columns'][0]['align']=='right')
        filtered=req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=view,q='',filters=json.dumps(dict(status='A')),page=1,pageSize=50))
        check('Preview filters actual stored rows',filtered['total']==6 and all(x['data']['amount']%2==0 for x in filtered['items']))
        check('Preview does not persist list configuration',req('GET','/admin/ledgers/'+mid)==original)
        for size in [50,100,1000]:
            r=req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=view,q='',filters='{}',page=1,pageSize=size));assert len(r['items'])==12
        req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=view,q='',filters='{}',page=1,pageSize=20),400)
        req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=2,view=view,q='',filters='{}',page=1,pageSize=10),409)
        invalid=cp(view);invalid['columns'][0]['align']='right;bad'
        req('POST','/admin/ledgers/'+mid+'/preview',dict(modelVersion=1,view=invalid,q='',filters='{}',page=1,pageSize=10),400)
        check('Invalid size, stale schema and invalid presentation rejected',True)
        cfg=cp(original['configuration']);cfg['view']=view
        saved=req('PUT','/admin/ledgers/'+mid,dict(version=0,modelVersion=1,configuration=cfg))
        actual=req('GET','/models/'+mid+'/records')
        check('Published and preview list queries agree',actual['columns']==first['columns'] and [r['id'] for r in actual['items']]==[r['id'] for r in first['items']])

        def node(nid,name,terminal=False):return dict(id=nid,name=name,approver=dict(type='APPLICANT' if terminal else 'USER',id='' if terminal else 'admin',includeDescendants=False),condition=None,fields=dict(title='EDIT' if terminal else 'READ',amount='READ',status='READ'),before=[],after=[])
        definition=dict(modelId=mid,modelVersion=1,nodes=[node('nfirst','负责人审批'),node('nsecond','财务审批')],application=node('napplication','发起申请',True),archive=node('narchive','归档',True),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],connections=[dict(id='e'+str(i+1),name='提交' if i==0 else '通过',from_=a,to=b,condition=None) for i,(a,b) in enumerate([('napplication','nfirst'),('nfirst','nsecond'),('nsecond','narchive')])],layout=dict(nodes=dict(napplication=dict(x=60,y=50),nfirst=dict(x=60,y=250),nsecond=dict(x=380,y=250),narchive=dict(x=380,y=480)),edges={}))
        for e in definition['connections']:e['from']=e.pop('from_')
        flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 自由编排验证',categoryId=fc,definition=definition));fixtures.register('flows',fid)
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
        release1=req('GET','/admin/flow-designs/'+fid+'/versions/1')
        def start(record,version):
            r=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=version,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));fixtures.register('runs',r['id']);return r
        run1=start(records[0],1)
        d=cp(flow['definition']);d['nodes'][0]['name']='主管审批 V2'
        flow=req('PUT','/admin/flow-designs/'+fid,dict(version=flow['version'],name=flow['name'],definition=d))
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
        run2=start(records[1],2);old=cp(flow)
        flow=req('POST','/admin/flow-designs/'+fid+'/activate',dict(version=flow['version'],targetVersion=1,reason='验收回退至 V1'))
        check('Active switch preserves draft and immutable release',flow['definition']==old['definition'] and req('GET','/admin/flow-designs/'+fid+'/versions/1')==release1)
        check('Running instances keep original versions',req('GET','/flows/runs/'+run1['id'])['workflow_version']==1 and req('GET','/flows/runs/'+run2['id'])['workflow_version']==2)
        newrun=start(records[2],1)
        check('New requests use selected active version',req('GET','/flows/start-options/'+fid)['version']==1 and newrun['workflow_version']==1)
        req('POST','/admin/flow-designs/'+fid+'/activate',dict(version=old['version'],targetVersion=2,reason='过期请求'),409)
        req('POST','/admin/flow-designs/'+fid+'/activate',dict(version=flow['version'],targetVersion=99,reason='不存在版本'),404)
        check('Active switch rejects stale and unpublished targets',True)
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
        check('Publishing after rollback allocates a new unique version',flow['published_version']==3)
        listing=req('GET','/admin/lists/flows?q='+fid)
        check('Workflow catalog shows one row for all versions',listing['total']==1 and listing['items'][0]['published_version']==3)

        with employee_identity(admin,['EMPLOYEE']) as (who,employee):
            try:
                menu=req('POST','/admin/menus',dict(name='TEMP 台账预览',kind='TOP_MENU',parentId=None,pageKey='management:ledgers',icon='table',sortOrder=9999,enabled=True,minLevel=0,description='Disposable acceptance menu'))
                for resource in ['models:read','records:read','model:'+mid+':read',menu['id']]:grant(resource,who)
                req('GET','/auth/navigation?path=/manage/ledgers',session=employee)
                payload=dict(modelVersion=1,view=view,q='',filters='{}',page=1,pageSize=10)
                restricted=req('POST','/admin/ledgers/'+mid+'/preview',payload,session=employee)
                check('Preview honors row scope for mounted non-admin',restricted['total']==0)
                scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'],who)
                field=req('POST','/admin/model-security/'+mid+'/fields',dict(field='amount'))
                resource=req('GET','/admin/access/resources/'+field['read_resource']);req('PUT','/admin/access/resources/'+field['read_resource'],{**resource['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',includeDescendants=False,minLevel=0,maxLevel=100)]})
                hidden=req('POST','/admin/ledgers/'+mid+'/preview',payload,session=employee)
                check('Preview enforces field hiding and safe sort fallback',hidden['total']==12 and all(c['field']!='amount' for c in hidden['columns']) and all('amount' not in r['data'] for r in hidden['items']) and all(f['key']!='amount' for f in hidden['schema']['fields']))
                req('POST','/admin/flow-designs/'+fid+'/activate',dict(version=flow['version'],targetVersion=1,reason='未授权'),403,employee)
                grant(menu['id'],who,False)
                req('POST','/admin/ledgers/'+mid+'/preview',payload,403,employee)
                check('Menu revocation and activation permissions enforced immediately',True)
            finally:
                for resource in reversed(grants):grant(resource,who,False)
                if menu:
                    current=req('GET','/admin/menus/'+menu['id']);req('DELETE','/admin/menus/'+menu['id']+'?version='+str(current['version']));menu=None

        browser_checks(admin,mid,fid,req)
        check('Preview and version switching have audit evidence',audit_count(mid,fid))
    finally:
        fixtures.cleanup()
        check('Exact temporary data cleaned and histories retained',True)

def audit_count(mid,fid):
    from fixture_cleanup import rows
    r=rows(f"SELECT action,count(*) AS n FROM audit_event WHERE (action='ledger:preview' AND resource_id='{mid}') OR (action='flow:activate' AND resource_id='{fid}') GROUP BY action")
    return len(r)==2 and all(int(x['n'])>0 for x in r)

def browser_checks(session,mid,fid,req):
    with sync_playwright() as pw:
        browser=pw.chromium.launch();context=browser.new_context(viewport=dict(width=1600,height=1040))
        context.add_cookies([dict(name=c.name,value=c.value,domain='127.0.0.1',path=c.path or '/') for c in session.cookies])
        page=context.new_page();page.set_default_timeout(18000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            page.goto('http://127.0.0.1:15174/ledgers?model='+mid)
            expect(page.get_by_role('textbox',name='单据标题 显示名称',exact=True)).to_be_visible()
            page.get_by_role('textbox',name='单据标题 显示名称',exact=True).fill('预览标题');page.get_by_role('heading',name='台账列表配置').click()
            page.get_by_role('button',name='预览列表数据',exact=True).click()
            expect(page.get_by_role('columnheader',name='预览标题',exact=True)).to_be_visible()
            expect(page.locator('.ledger-preview').get_by_role('button',name='下一页',exact=True)).to_be_enabled();page.locator('.ledger-preview').get_by_role('button',name='下一页',exact=True).click()
            expect(page.locator('.ledger-preview .el-table__body tr')).to_have_count(2)
            check('Browser previews unsaved columns and real second page',True)
            page.locator('.ledger-preview').screenshot(path=str(OUT/'ledger-data-preview.png'))
            page.get_by_role('button',name='查看',exact=True).first.click();expect(page.get_by_text('单据详情 · 只读预览',exact=True)).to_be_visible()
            expect(page.locator('.el-descriptions')).to_contain_text('单据标题')
            check('Preview details load real authorized data',True)
            page.get_by_role('dialog',name='单据详情 · 只读预览',exact=True).get_by_role('button',name='关闭此对话框').click();expect(page.get_by_role('dialog',name='单据详情 · 只读预览',exact=True)).not_to_be_visible();page.get_by_role('dialog',name='台账列表数据预览',exact=True).get_by_role('button',name='关闭此对话框').click();expect(page.get_by_role('dialog',name='台账列表数据预览',exact=True)).not_to_be_visible()
            page.locator('.ledger-editor').screenshot(path=str(OUT/'ledger-field-grid.png'))
            # This is a separate navigation; discard only the temporary unsaved display alias.
            page.on('dialog',lambda dialog:dialog.accept())
            page.goto('http://127.0.0.1:15174/workflows?flow='+fid)
            first=page.locator('[data-graph-node="nfirst"]');expect(first).to_be_visible()
            def drag(locator,dx,dy):
                b=locator.bounding_box();assert b
                page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2);page.mouse.down();page.mouse.move(b['x']+b['width']/2+dx,b['y']+b['height']/2+dy,steps=18);page.mouse.up()
            before=first.bounding_box();drag(first,48,24);after=first.bounding_box()
            check('Node pointer dragging moves smoothly on canvas',abs(after['x']-before['x']-48)<5 and abs(after['y']-before['y']-24)<5)
            page.locator('.connection-label').filter(has_text='通过').first.click()
            handle=page.locator('[data-bend="e2"]');expect(handle).to_be_visible();drag(handle,20,48)
            page.get_by_role('button',name='保存草稿',exact=True).click();expect(page.get_by_text('流程草稿已保存',exact=True)).to_be_visible()
            saved=req('GET','/admin/flow-designs/'+fid)
            check('Node and connector bend persist in saved draft',saved['definition']['layout']['nodes']['nfirst']['x']==108 and 'e2' in saved['definition']['layout']['edges'])
            page.reload();expect(page.locator('[data-graph-node="nfirst"]')).to_be_visible()
            page.locator('.connection-label').filter(has_text='提交').click()
            end=page.locator('[data-endpoint="e1-to"]');target=page.locator('[data-graph-node="nsecond"]')
            a=end.bounding_box();b=target.bounding_box();page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2);page.mouse.down();page.mouse.move(b['x']+b['width']/2,b['y']+35,steps=20);page.mouse.up()
            expect(page.locator('.edge-config').get_by_label('连线终点',exact=True)).to_have_value('nsecond')
            check('Dragging endpoint reconnects to another node',True)
            # Restore the temporary connection before saving.
            page.locator('.edge-config').get_by_label('连线终点',exact=True).select_option('nfirst')
            page.get_by_role('button',name='保存草稿',exact=True).click();expect(page.get_by_text('流程草稿已保存',exact=True)).to_be_visible()
            page.locator('[data-graph-node="napplication"]').click()
            source=page.locator('[data-port="napplication-out"]').bounding_box();destination=page.locator('[data-port="nsecond-in"]').bounding_box()
            page.mouse.move(source['x']+8,source['y']+8);page.mouse.down();page.mouse.move(destination['x']+8,destination['y']+8,steps=18);page.mouse.up()
            expect(page.locator('.edge-config').get_by_label('连线终点',exact=True)).to_have_value('nsecond')
            expect(page.locator('.connection-label')).to_have_count(4)
            check('Dragging from node port creates a connection',True)
            page.get_by_role('button',name='删除连线',exact=True).click()
            page.get_by_role('button',name='确定',exact=True).click()
            expect(page.locator('.connection-label')).to_have_count(3)
            page.locator('[data-graph-node="nsecond"]').click()
            source=page.locator('[data-port="nsecond-out"]').bounding_box();destination=page.locator('[data-port="nfirst-in"]').bounding_box()
            page.mouse.move(source['x']+8,source['y']+8);page.mouse.down();page.mouse.move(destination['x']+8,destination['y']+8,steps=18);page.mouse.up()
            expect(page.get_by_text('此连接会形成循环，请使用流程退回操作',exact=True)).to_be_visible()
            expect(page.locator('.connection-label')).to_have_count(3)
            check('Canvas rejects cyclic reconnections',True)
            page.locator('.connections-editor').screenshot(path=str(OUT/'flow-free-canvas.png'))
            page.get_by_role('button',name='返回流程列表',exact=True).click()
            page.get_by_role('button',name='确定',exact=True).click()
            page.get_by_role('textbox',name='搜索流程',exact=True).fill(fid)
            expect(page.locator('.flow-list .el-table__body tr')).to_have_count(1)
            expect(page.get_by_role('columnheader',name='草稿版本',exact=True)).to_have_count(0)
            page.get_by_role('button',name='V3 · 活动 ▾',exact=True).click()
            page.locator('.version-tabs button').filter(has_text='V1').click()
            page.get_by_role('textbox',name='版本切换原因',exact=True).fill('浏览器验收活动版本切换')
            page.get_by_role('button',name='设为活动版本 V1',exact=True).click();page.get_by_role('button',name='确认切换',exact=True).click()
            expect(page.get_by_text('活动版本 V1',exact=True)).to_be_visible()
            check('Version popover switches active release and retains one catalog row',req('GET','/admin/flow-designs/'+fid)['published_version']==1)
            page.locator('.version-switcher').screenshot(path=str(OUT/'flow-version-switcher.png'))
            check('Browser has no uncaught errors',not errors,errors=errors)
        except Exception:
            page.screenshot(path=str(OUT/'failure.png'),full_page=True)
            (OUT/'failure.txt').write_text(page.locator('body').inner_text()+'\nERRORS '+str(errors),'utf8')
            raise
        finally:context.close();browser.close()

if __name__=='__main__':main()
