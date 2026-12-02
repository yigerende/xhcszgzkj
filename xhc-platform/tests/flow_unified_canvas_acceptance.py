"""Unified workflow editor: real draft persistence and disposable exact-ID fixtures."""
import json,uuid
from copy import deepcopy as cp
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup
from playwright.sync_api import sync_playwright,expect

OUT=ROOT/'docs/verification/flow-unified-canvas-20261116'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]

def check(name,value):
    checks.append(dict(name=name,passed=bool(value)))
    (OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if value else 'FAIL ')+name,flush=True)
    assert value,name

def main():
    a=login('admin');fixtures=FixtureCleanup();mid='canvas_'+uuid.uuid4().hex[:8];fid=mid+'_connections'
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
        assert r.status_code==200,(path,r.status_code,r.text[:450])
        return r.json() if r.content else None
    try:
        formal=req('GET','/admin/flow-designs/rd_initiation')
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=formal['category_id']
        schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[]),dict(key='amount',label='金额',type='money',required=False,width=1,options=[])])
        m=req('POST','/admin/models',dict(id=mid,name='TEMP 统一画布验收',description='Disposable fixture',categoryId=mc,schema=schema));fixtures.register('models',mid)
        req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
        def node(id):return dict(id=id,name=id,approver=dict(type='APPLICANT' if id in ['napplication','narchive'] else 'USER',id='' if id in ['napplication','narchive'] else 'admin',includeDescendants=False),condition=None,fields=dict(title='READ' if id=='narchive' else 'EDIT',amount='READ'),before=[],after=[])
        d=dict(modelId=mid,modelVersion=1,nodes=[node('nfirst'),node('nsecond')],application=node('napplication'),archive=node('narchive'),beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'],connections=[dict(id='eentry',name='大额审批',from_='napplication',to='nfirst',condition=dict(field='amount',op='GE',value=100)),dict(id='eother',name='小额审批',from_='napplication',to='nsecond',condition=dict(field='amount',op='LT',value=100)),dict(id='efirst',name='完成大额',from_='nfirst',to='narchive',condition=None),dict(id='esecond',name='完成小额',from_='nsecond',to='narchive',condition=None)])
        for e in d['connections']:e['from']=e.pop('from_')
        flow=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 同一画布配置',categoryId=fc,definition=d));fixtures.register('flows',fid)
        flow=req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
        release=cp(req('GET','/admin/flow-designs/'+fid+'/versions/1'))
        parallel={k:cp(v) for k,v in d.items() if k!='connections'}
        parallel['routing']=[dict(id='gparallel',type='PARALLEL',branches=[dict(id='bfirst',name='技术路径',match='ALL',conditions=[],default=False,steps=[dict(node='nfirst')]),dict(id='bsecond',name='业务路径',match='ALL',conditions=[],default=False,steps=[dict(node='nsecond')])])]
        pid=mid+'_parallel';req('POST','/admin/flow-designs',dict(id=pid,name='TEMP 并行画布',categoryId=fc,definition=parallel));fixtures.register('flows',pid)
        with sync_playwright() as pw:
            b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1680,height=1100),reduced_motion='reduce')
            c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(16000)
            errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda dialog:dialog.accept())
            def save(id=fid):
                with p.expect_response(lambda r:'/api/admin/flow-designs/'+id in r.url and r.request.method=='PUT') as response:p.get_by_role('button',name='保存草稿',exact=True).click()
                assert response.value.status==200,response.value.text()[:400]
                return req('GET','/admin/flow-designs/'+id)['definition']
            try:
                p.goto('http://127.0.0.1:15174/workflows?flow='+fid)
                expect(p.locator('.workflow-canvas-toolbar button')).to_have_text(['流程编排','节点信息','出口信息'])
                expect(p.locator('[data-graph-node]')).to_have_count(4)
                p.get_by_role('button',name='节点信息',exact=True).click();expect(p.locator('.workflow-node-table tbody tr')).to_have_count(4)
                p.get_by_role('button',name='流程编排',exact=True).click()
                check('One workflow canvas and node information share unchanged configuration',save()==d)
                p.get_by_role('button',name='＋ 审批',exact=True).drag_to(p.locator('.connection-board'),target_position=dict(x=620,y=180))
                expect(p.locator('[data-graph-node]')).to_have_count(5)
                p.get_by_role('button',name='节点信息',exact=True).click();expect(p.locator('.workflow-node-table tbody tr')).to_have_count(5)
                check('New canvas node immediately appears in node information',True)
                p.get_by_role('button',name='撤销上一步',exact=True).click();expect(p.locator('.workflow-node-table tbody tr')).to_have_count(4)
                p.get_by_role('button',name='重做下一步',exact=True).click();expect(p.locator('.workflow-node-table tbody tr')).to_have_count(5)
                row=p.locator('.workflow-node-table tbody tr').filter(has_text='新审批节点')
                row.get_by_role('button',name='配置节点',exact=True).click();p.locator('.wfd-inspector').get_by_role('button',name='删除节点',exact=True).click();p.get_by_role('button',name='确定',exact=True).click()
                expect(p.locator('.workflow-node-table tbody tr')).to_have_count(4)
                check('Node deletion and undo redo work without losing the node information view',save()['connections']==d['connections'])
                row=p.locator('.workflow-node-table tbody tr').filter(has_text='nfirst')
                row.locator('td').nth(2).get_by_role('button').click();dialog=p.get_by_role('dialog',name='操作人设置 · nfirst',exact=True)
                dialog.get_by_label('审批人来源',exact=True).select_option('APPLICANT');dialog.get_by_role('button',name='应用设置',exact=True).click()
                for index,phase in [(4,'before'),(5,'after')]:
                    row.locator('td').nth(index).get_by_role('button').click();dialog=p.get_by_role('dialog',name=('节点前设置' if phase=='before' else '节点后设置')+' · nfirst',exact=True)
                    dialog.get_by_role('button',name='＋ 添加赋值',exact=True).click();dialog.get_by_label('赋值目标字段',exact=True).click();p.get_by_role('option',name='标题',exact=True).click();dialog.get_by_label('赋值固定值',exact=True).fill('TEMP '+phase);dialog.get_by_role('button',name='应用设置',exact=True).click()
                row.get_by_role('button',name='设置意见',exact=True).click();dialog=p.get_by_role('dialog',name='签字意见设置 · nfirst',exact=True);dialog.get_by_label('签字意见输入提示',exact=True).fill('TEMP 节点意见');dialog.get_by_role('button',name='应用设置',exact=True).click()
                row.locator('td').nth(3).get_by_role('button').click();dialog=p.get_by_role('dialog',name='节点表单工作台',exact=True);expect(dialog).to_be_visible();expect(dialog.locator('.node-editor-lock')).to_have_attribute('aria-busy','false');dialog.get_by_role('button',name='取消',exact=True).click()
                updated=save();n=next(n for n in updated['nodes'] if n['id']=='nfirst')
                check('Operator hooks assignments opinion and form workbench remain usable',n['approver']['type']=='APPLICANT' and n['assignments']['before'][0]['value']=='TEMP before' and n['assignments']['after'][0]['value']=='TEMP after' and n['opinion']['placeholder']=='TEMP 节点意见')
                p.screenshot(path=str(OUT/'node-information.png'))
                p.get_by_role('button',name='流程编排',exact=True).click()
                p.get_by_label('在连线 大额审批 插入节点',exact=True).click();p.get_by_role('menuitem',name='插入办理节点',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(5)
                new_id=p.locator('.connection-node.selected').get_attribute('data-graph-node')
                added=save();entry=next(e for e in added['connections'] if e['id']=='eentry')
                check('Inserting at an exit preserves its condition and connects the new step',entry['to']==new_id and entry['condition']==d['connections'][0]['condition'] and any(e['from']==new_id and e['to']=='nfirst' and e['condition'] is None for e in added['connections']))
                p.get_by_role('button',name='撤销上一步',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(4)
                p.get_by_role('button',name='重做下一步',exact=True).click();expect(p.locator('[data-graph-node]')).to_have_count(5)
                check('Exit insertion is a single undoable configuration change',save()==added)
                p.locator('.connection-label').filter(has_text='大额审批').click();expect(p.get_by_label('连线终点',exact=True).locator('option[value="napplication"]')).to_have_count(0);p.get_by_label('连线起点',exact=True).select_option('nfirst');expect(p.get_by_label('连线起点',exact=True)).to_have_value('napplication')
                check('Invalid endpoint edits cannot create a cycle or enter the application',save()['connections']==added['connections'])
                p.get_by_label('连线名称',exact=True).fill('大额路径已更新');p.get_by_placeholder('比较值',exact=True).fill('120');changed=save()
                p.reload();expect(p.locator('.workflow-canvas-toolbar button')).to_have_text(['流程编排','节点信息','出口信息']);p.locator('.connection-label').filter(has_text='大额路径已更新').click();expect(p.get_by_placeholder('比较值',exact=True)).to_have_value('120')
                check('Connection conditions and node settings persist after reload',req('GET','/admin/flow-designs/'+fid)['definition']==changed)
                p.screenshot(path=str(OUT/'unified-connections.png'))
                p.get_by_role('button',name='出口信息',exact=True).click();expect(p.locator('.workflow-exits tbody tr')).to_have_count(5)
                p.get_by_label('按源节点筛选出口',exact=True).select_option('napplication');expect(p.locator('.workflow-exits tbody tr')).to_have_count(2)
                p.get_by_label('eother 出口名称',exact=True).fill('小额路径已更新');p.locator('[data-exit-id="eother"]').get_by_role('button',name='配置',exact=True).click();expect(p.locator('.wfd-inspector .edge-config')).to_be_visible();p.screenshot(path=str(OUT/'exit-information.png'))
                p.get_by_role('button',name='流程编排',exact=True).click();expect(p.locator('.connection-label').filter(has_text='小额路径已更新')).to_be_visible();save()
                check('Exit information table and canvas edit the same connections',True)
                p.get_by_role('button',name='出口信息',exact=True).click();p.get_by_role('button',name='新增出口',exact=True).click();expect(p.locator('.workflow-exits tbody tr')).to_have_count(6);expect(p.locator('.wfd-inspector .edge-config')).to_be_visible();p.get_by_label('连线名称',exact=True).fill('临时出口');p.locator('.wfd-inspector').get_by_role('button',name='删除连线',exact=True).click();p.get_by_role('button',name='确定',exact=True).click();expect(p.locator('.workflow-exits tbody tr')).to_have_count(5);check('Exit table supports adding and deleting an outlet in the same draft',True)
                p.get_by_role('button',name='流程编排',exact=True).click()
                p.get_by_role('button',name='节点信息',exact=True).click();row=p.locator('.workflow-node-table tbody tr').filter(has_text='nfirst');row.locator('td').nth(2).get_by_role('button').click();dialog=p.get_by_role('dialog',name='操作人设置 · nfirst',exact=True)
                dialog.get_by_role('button',name='＋ 配置多个操作组',exact=True).click();dialog.get_by_label('操作组 1 名称',exact=True).fill('研发审批组');dialog.get_by_role('button',name='添加操作组',exact=True).click();dialog.get_by_label('操作组 2 名称',exact=True).fill('财务审批组');dialog.get_by_label('审批人来源',exact=True).nth(1).select_option('APPLICANT')
                expect(dialog.get_by_label('节点处理方式').locator('option')).to_have_text(['非会签','会签','依次逐个处理','抄送（不需提交）','抄送（需提交）']);dialog.get_by_label('节点处理方式').select_option('COPY_ACK');expect(dialog.get_by_role('button',name='应用设置',exact=True)).to_be_in_viewport();p.screenshot(path=str(OUT/'operator-groups-dialog.png'));dialog.get_by_role('button',name='应用设置',exact=True).click()
                configured=save();n=next(n for n in configured['nodes'] if n['id']=='nfirst');check('Multiple operator groups and five processing choices persist',n['kind']=='COPY_ACK' and n['approvalMode']=='ALL' and len(n['approverPolicy']['groups'])==2 and set(n['fields'].values())=={'READ'})
                p.screenshot(path=str(OUT/'operator-groups.png'))
                p.goto('http://127.0.0.1:15174/workflows?flow='+pid);expect(p.locator('[data-graph-node="gparallel"]')).to_be_visible()
                p.get_by_label('在连线 技术路径 插入节点',exact=True).click();p.get_by_role('menuitem',name='办理',exact=True).click()
                branch=save(pid);new=branch['routing'][0]['branches'][0]['steps'][0]['node']
                check('Unified canvas inserts directly into a parallel branch',branch['routing'][0]['type']=='PARALLEL' and branch['routing'][0]['branches'][0]['steps']==[dict(node=new),dict(node='nfirst')] and branch['routing'][0]['branches'][1]==parallel['routing'][0]['branches'][1] and 'connections' not in branch)
                p.locator('.connection-label').filter(has_text='业务路径').click();p.get_by_label('移动已有节点',exact=True).select_option(new);p.get_by_role('button',name='移到此处',exact=True).click();moved=save(pid)
                check('Moving a node between branches retains the parallel split and join',moved['routing'][0]['branches'][0]['steps']==[dict(node='nfirst')] and moved['routing'][0]['branches'][1]['steps']==[dict(node=new),dict(node='nsecond')])
                p.locator('[data-graph-node="gparallel"]').click();p.get_by_role('button',name='＋ 增加路径',exact=True).click();expect(p.locator('.canvas-context button')).to_have_count(5)
                check('Branch path management remains on the same canvas',len(save(pid)['routing'][0]['branches'])==3)
                p.screenshot(path=str(OUT/'unified-parallel.png'))
                p.goto('http://127.0.0.1:15174/workflows?flow=rd_initiation');expect(p.locator('.workflow-canvas-toolbar button')).to_have_text(['流程编排','节点信息','出口信息']);p.get_by_role('button',name='节点信息',exact=True).click();expect(p.locator('.workflow-node-table')).to_be_visible()
                check('Existing research design opens both views without modification',req('GET','/admin/flow-designs/rd_initiation')==formal)
                nav=p.locator('#navigation');expect(nav.get_by_role('link',name='公告管理',exact=True)).to_have_count(0)
                check('Documents follow CRM under business modules',nav.locator('a[href="/crm"] + a[href="/documents"]').count()==1)
                p.keyboard.press('Control+k');dialog=p.get_by_role('dialog',name='搜索工作入口',exact=True);expect(dialog).to_be_visible();dialog.get_by_placeholder('输入应用或功能名称',exact=True).fill('公告');expect(dialog.locator('.ep-search-result')).to_have_count(0);p.keyboard.press('Escape')
                check('Announcement entry is removed from backend navigation and quick search',True)
                p.goto('http://127.0.0.1:5173/manage/notices');expect(p.get_by_role('heading',name='公告资讯管理',exact=True)).to_be_visible()
                check('Employee announcement management remains available',True)
                check('No uncaught browser errors',not errors)
                check('Published workflow snapshot is unchanged',req('GET','/admin/flow-designs/'+fid+'/versions/1')==release)
            finally:
                if errors:(OUT/'browser-errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2),'utf8')
                c.close();b.close()
    finally:
        fixtures.cleanup();check('Temporary models and flows cleaned',True)

if __name__=='__main__':main()
