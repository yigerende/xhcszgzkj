"""Isolated HTTP/browser acceptance for shared workflow logic and portal permissions."""
import json,uuid
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-logic-workplaces-20261116'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,value):
    checks.append(dict(name=name,passed=bool(value)))
    (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True);assert value,name

def main():
    a=login('admin');fixtures=FixtureCleanup();mid='shared_'+uuid.uuid4().hex[:8];fid=mid+'_flow';portal=None;menu=None;grants=[]
    def req(method,path,body=None,status=200,session=None):
        r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:600]);return r.json() if r.content else None
    def grant(resource,who):
        old=req('GET','/admin/access/resources/'+resource);rules=old['rules']+[dict(subjectType='USER',subjectId=who,includeDescendants=False,minLevel=0,maxLevel=100)]
        req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':rules});grants.append((resource,who))
    def create_record(data,workflow=False):
        r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,**(dict(workflow=dict(id=fid,version=1,revision=0)) if workflow else {})))
        fixtures.register('records',r['id']);return r
    try:
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
        schema=dict(titleField='title',fields=[dict(key=k,label=l,type=t,required=k=='title',width=1,options=[]) for k,l,t in [('title','单据标题','text'),('person','业务人员','person'),('person_name','人员姓名','text'),('trigger','条件值','text'),('result','联动结果','text')]],workspace=dict(views=[dict(id='main',name='全部授权记录',type='LIST',columns=['person','result'])]))
        m=req('POST','/admin/models',dict(id=mid,name='TEMP 统一联动验收',description='Disposable acceptance',categoryId=mc,schema=schema));fixtures.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
        def rule(value):return dict(id='shared_rule',name='统一条件赋值',conditions=[dict(field='trigger',op='EQ',value='YES')],match='ALL',effects=[dict(type='SET',field='result',value=value)])
        logic=dict(rules=[rule('SHARED')],dataLinks=[dict(id='directory_link',name='统一人员姓名带出',trigger='person',source=dict(type='DIRECTORY'),matches=[dict(source='id',field='person')],mappings=[dict(source='name',target='person_name')],conditions=[],match='ALL',empty='KEEP',multiple='ERROR')])
        def node(id,terminal=False):return dict(id=id,name=id,approver=dict(type='APPLICANT' if terminal else 'USER',id='' if terminal else 'admin',includeDescendants=False),condition=None,fields={f['key']:'READ' if id=='narchive' else 'EDIT' for f in schema['fields']},before=[],after=[],formView=dict(mode='CUSTOM',config=dict(columns=3,rules=[rule('LOCAL')],dataLinks=[],events=[])))
        d=dict(modelId=mid,modelVersion=1,nodes=[node('nfirst'),node('nsecond')],application=node('napplication',True),archive=node('narchive',True),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],formLogic=logic)
        flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 统一联动和画布',categoryId=fc,definition=d));fixtures.register('flows',fid)
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']));release=cp(req('GET','/admin/flow-designs/'+fid+'/versions/1'))
        start=req('GET','/flows/'+fid+'/start-schema?version=1')
        check('Application receives workflow shared logic and independent node layout',start['presentation']['rules']==logic['rules'] and start['presentation']['dataLinks']==logic['dataLinks'] and start['presentation']['columns']==3)
        users=req('GET','/admin/users');admin_name=next(u['displayName'] for u in users if u['username']=='admin')
        preview=req('POST','/form-links/resolve',dict(modelId=mid,modelVersion=1,workflowId=fid,workflowVersion=1,workflowRevision=0,changed=['person'],data=dict(person=dict(id='admin',label=admin_name))))
        check('Application data linkage executes authorized directory lookup',preview['patch']['person_name']==admin_name)
        rec=create_record(dict(title='TEMP shared flow',trigger='YES',person=dict(id='admin',label=admin_name)),True)
        check('Server save enforces shared conditional and data linkage',rec['data']['result']=='SHARED' and rec['data']['person_name']==admin_name)
        run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));fixtures.register('runs',run['id'])
        check('Approval schema uses the identical workflow rule set',run['schema']['presentation']['rules']==logic['rules'] and run['schema']['presentation']['dataLinks']==logic['dataLinks'])
        for i in range(2):
            run=req('GET','/flows/runs/'+run['id']);task=run['taskId']
            filled=req('POST','/form-links/resolve',dict(modelId=mid,modelVersion=1,runId=run['id'],taskId=task,changed=['person'],data=dict(person=dict(id='admin',label=admin_name))))
            assert filled['patch']['person_name']==admin_name
            run=req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=task,decision='APPROVE',comment='TEMP verify',patch=dict(result='TAMPERED')))
        run=req('GET','/flows/runs/'+run['id'])
        check('Both approval nodes recompute shared rules and archive retains layout',run['status']=='APPROVED' and run['data']['result']=='SHARED' and run['schema']['presentation']['columns']==3)
        invalid=cp(d);invalid['formLogic']['events']=[]
        req('PUT','/admin/flow-designs/'+fid,dict(version=flow['version'],name=flow['name'],definition=invalid),400)
        check('Shared logic contract rejects unrelated node events',True)

        with sync_playwright() as pw:
            b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1680,height=1050));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(15000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda dialog:dialog.accept())
            try:
                p.goto('http://127.0.0.1:15174/workflows?flow='+fid);undo=p.get_by_role('button',name='撤销上一步',exact=True);redo=p.get_by_role('button',name='重做下一步',exact=True);expect(undo).to_be_disabled()
                first=p.locator('[data-graph-node="nfirst"]');expect(first).to_be_visible();first.focus();before=first.bounding_box();first.press('ArrowRight');after=first.bounding_box();expect(undo).to_be_enabled();undo.click();expect(redo).to_be_enabled();reverted=first.bounding_box();redo.click();redone=first.bounding_box()
                check('Canvas move supports undo and redo',abs(after['x']-before['x']-8)<2 and abs(reverted['x']-before['x'])<2 and abs(redone['x']-after['x'])<2)
                p.locator('.connection-label').first.click();edge='route_napplication_nfirst';end=p.locator('[data-endpoint="'+edge+'-to"]');expect(end).to_be_visible()
                e=end.bounding_box();n=first.bounding_box();p.mouse.move(e['x']+e['width']/2,e['y']+e['height']/2);p.mouse.down();p.mouse.move(n['x'],n['y']+n['height']*.3,steps=18);p.mouse.up()
                def save():
                    with p.expect_response(lambda r:'/api/admin/flow-designs/'+fid in r.url and r.request.method=='PUT'):p.get_by_role('button',name='保存草稿',exact=True).click()
                    return req('GET','/admin/flow-designs/'+fid)
                saved=save();anchor=saved['definition']['layout']['anchors'][edge]['to']
                check('Structured mode allows endpoint attachment along node sides',anchor['side']=='left' and abs(anchor['offset']-.3)<.04 and 'connections' not in saved['definition'])
                undo.click();undone=save();check('Undo after save uses latest optimistic version',edge not in undone['definition'].get('layout',{}).get('anchors',{}))
                redo.click();save();p.reload();expect(first).to_be_visible();check('Endpoint attachment survives save and reload',req('GET','/admin/flow-designs/'+fid)['definition']['layout']['anchors'][edge]['to']==anchor)
                p.get_by_label('缩小画布',exact=True).click();p.locator('.connection-label').first.click()
                def drag_endpoint(target,xf,yf):
                    start=p.locator('[data-endpoint="'+edge+'-to"]').bounding_box();end=target.bounding_box()
                    p.mouse.move(start['x']+start['width']/2,start['y']+start['height']/2);p.mouse.down();p.mouse.move(end['x']+end['width']*xf,end['y']+end['height']*yf,steps=14);p.mouse.up()
                drag_endpoint(first,1,.7);scaled=save()['definition']['layout']['anchors'][edge]['to']
                check('Scaled canvas resolves endpoint coordinates correctly',scaled['side']=='right' and abs(scaled['offset']-.7)<.04)
                drag_endpoint(p.locator('.connection-board'),.03,.03)
                check('Dropping endpoint on blank canvas keeps original attachment',save()['definition']['layout']['anchors'][edge]['to']==scaled)
                drag_endpoint(p.locator('[data-graph-node="nsecond"]'),0,.4)
                p.get_by_role('button',name='转换',exact=True).click();p.locator('.connection-label').first.click()
                expect(p.get_by_label('连线终点',exact=True)).to_have_value('nsecond')
                undo.click();expect(p.get_by_role('button',name='启用自由连线',exact=True)).to_be_visible()
                check('Cross-node reconnection and conversion undo together','connections' not in save()['definition'])
                p.get_by_role('button',name='启用自由连线',exact=True).click();p.get_by_role('button',name='转换',exact=True).click();expect(p.locator('.connections-editor')).to_be_visible();undo.click();expect(p.get_by_role('button',name='启用自由连线',exact=True)).to_be_visible();redo.click();expect(p.locator('.connections-editor')).to_be_visible()
                check('Serial conversion is one undoable operation',True)
                undo.click();first.focus();first.press('ArrowDown');expect(redo).to_be_disabled();check('New changes clear redo history',True)
                p.get_by_role('button',name='高级设置',exact=True).click();p.get_by_role('button',name='条件联动',exact=True).click();expect(p.locator('.flow-logic-editor')).to_have_attribute('aria-busy','false');p.get_by_label('规则名称').fill('所有节点共用规则')
                p.get_by_role('button',name='数据联动',exact=True).click();expect(p.locator('.flow-logic-editor')).to_contain_text('统一人员姓名带出');p.get_by_role('button',name='功能管理',exact=True).click();p.get_by_role('button',name='条件联动',exact=True).click();expect(p.get_by_label('规则名称')).to_have_value('所有节点共用规则')
                saved=save();check('Direct advanced sections preserve edits across switches and save shared logic',saved['definition']['formLogic']['rules'][0]['name']=='所有节点共用规则' and saved['definition']['formLogic']['dataLinks']==logic['dataLinks'])

                p.get_by_role('button',name='流程编排',exact=True).click();p.locator('[data-graph-node="nfirst"]').click();p.get_by_role('button',name='表单模板',exact=True).click();p.get_by_role('button',name='设计节点表单',exact=True).click();node_dialog=p.get_by_role('dialog',name='节点表单工作台');expect(node_dialog).to_be_visible();expect(node_dialog.get_by_role('tab',name='条件联动',exact=True)).to_have_count(0);expect(node_dialog.get_by_role('tab',name='数据联动',exact=True)).to_have_count(0);expect(node_dialog.get_by_role('tab',name='JS 代码块与事件',exact=True)).to_be_visible();expect(node_dialog.locator('.node-editor-lock')).to_have_attribute('aria-busy','false');p.wait_for_timeout(250);p.screenshot(path=str(OUT/'node-form-shared-logic.png'))
                expect(node_dialog.locator('.node-global-logic')).to_have_count(0)
                for width,height in [(1366,768),(1600,900)]:
                    p.set_viewport_size(dict(width=width,height=height));p.wait_for_timeout(180)
                    box=node_dialog.locator('.view-sheet-scroll').bounding_box()
                    check('Usable node canvas at '+str(width)+'x'+str(height),box['height']>=height*.5 and box['width']>=width*.55)
                    node_dialog.get_by_role('button',name='收起字段栏',exact=True).click();node_dialog.get_by_role('button',name='收起属性栏',exact=True).click()
                    expanded=node_dialog.locator('.view-sheet-scroll').bounding_box();check('Focus canvas expands without losing fields '+str(width),expanded['width']>=width*.94 and node_dialog.locator('[data-view-field]').count()==5)
                    node_dialog.get_by_role('button',name='展开字段栏',exact=True).click();node_dialog.get_by_role('button',name='展开属性栏',exact=True).click();p.screenshot(path=str(OUT/('node-workbench-'+str(width)+'.png')))
                node_dialog.get_by_role('button',name='取消',exact=True).click();expect(node_dialog).not_to_be_visible();p.wait_for_timeout(250)

                check('Node workbench keeps layout permissions and events without duplicate linkage tabs',True)
                p.screenshot(path=str(OUT/'workflow-designer.png'));check('Workflow editor has no uncaught browser errors',not errors)
            finally:c.close();b.close()
        check('Existing published definition remains immutable',req('GET','/admin/flow-designs/'+fid+'/versions/1')==release)

        with employee_identity(a,['EMPLOYEE'],with_position=True) as (who,employee):
            menu=req('POST','/admin/menus',dict(name='TEMP 门户台账',kind='TOP_MENU',parentId=None,pageKey='model:'+mid,icon='table',sortOrder=9999,enabled=True,minLevel=0,description='Disposable permission check'))
            for resource in ['portals:read','records:read','directory:read','model:'+mid+':read',menu['id']]:grant(resource,who)
            access_scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL'));grant(access_scope['resourceId'],who)
            u=next(u for u in req('GET','/admin/users') if u['username']==who);position=next(p['id'] for p in req('GET','/admin/positions') if p['enabled'])
            for i in range(12):create_record(dict(title='TEMP portal '+str(i),person=dict(id=who,label=u['displayName'])))
            create_record(dict(title='TEMP other person',person=dict(id='admin',label=admin_name)))
            def scope(kind,id,minimum=0):return dict(type=kind,id=id,descendants=False,minLevel=minimum,maxLevel=100)
            def w(id,audience,dataScope='SELF'):
                return dict(id=id,type='records',title='TEMP '+id,pageId='main',span=6,height=0,mobileVisible=True,mobileOrder=0,desktopVisible=True,showHeader=True,menuIds=[],audience=audience,sourceId=mid,recordView='main',recordDisplay=dict(fields=['person'],dataScope=dataScope,personField='person' if dataScope=='SELF' else ''))
            cfg=dict(name='TEMP 岗位组件授权验收',theme='blue',priority=0,isDefault=False,autoAssign=False,audience=[scope('ALL','*')],pages=[dict(id='main',title='我的工作',scopeEnabled=True)],widgets=[w('mine',[scope('POSITION',position)]),w('admin_only',[scope('ROLE','ADMIN')],'AUTHORIZED'),w('high_level',[scope('ALL','*',50)]),w('department',[scope('DEPARTMENT',u['orgId'])])])
            pc=req('GET','/admin/portals?pageSize=10')['items'][0]['category_id'];portal=req('POST','/admin/portals',{**cfg,'categoryId':pc});portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=portal['version']))
            visible=req('GET','/portal/layout?portalId='+portal['id'],session=employee)['configuration']['widgets']
            check('Same portal filters modules by position department role and security level',{w['id'] for w in visible}=={'mine','department'})
            one=req('GET','/portal/'+portal['id']+'/records/mine',session=employee);two=req('GET','/portal/'+portal['id']+'/records/mine?page=2&pageSize=10',session=employee)
            check('Self scope filters before count and real pagination',one['total']==12 and len(one['items'])==10 and len(two['items'])==2 and all(x['data']['person']['id']==who for x in one['items']+two['items']))
            for size in [50,100,1000]:assert len(req('GET','/portal/'+portal['id']+'/records/mine?pageSize='+str(size),session=employee)['items'])==12
            req('GET','/portal/'+portal['id']+'/records/mine?pageSize=20',status=400,session=employee)
            req('GET','/portal/'+portal['id']+'/records/admin_only',status=404,session=employee)
            req('GET','/portal/'+portal['id']+'/subject-records/mine',status=400,session=employee)
            check('Widget access cannot be bypassed by direct or alternate endpoints',True)
            pcfg=cp(portal['configuration']);pcfg['widgets'][0]['audience']=[scope('ROLE','ADMIN')];portal=req('PUT','/admin/portals/'+portal['id'],dict(version=portal['version'],configuration=pcfg));portal=req('POST','/admin/portals/'+portal['id']+'/publish',dict(version=portal['version']))
            req('GET','/portal/'+portal['id']+'/records/mine',status=404,session=employee)
            check('Changed widget permissions apply immediately to existing session',True)
    finally:
        if portal:
            p=req('GET','/admin/portals/'+portal['id']);req('DELETE','/admin/portals/'+p['id']+'?version='+str(p['version']))
        for resource,who in reversed(grants):
            g=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**g['resource'],'rules':[r for r in g['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]})
        if menu:
            m=req('GET','/admin/menus/'+menu['id']);req('DELETE','/admin/menus/'+m['id']+'?version='+str(m['version']))
        fixtures.cleanup();check('Temporary business configurations records and permissions cleaned',True)

if __name__=='__main__':main()
