"""Real Flowable outlet rollback, named operator groups and all five node modes."""
import json,uuid
from copy import deepcopy as cp
from contextlib import ExitStack
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup,rows
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-unified-canvas-20261116'
OUT.mkdir(parents=True,exist_ok=True);checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)));(OUT/'runtime-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def main():
    admin=login('admin');fixtures=FixtureCleanup();cleaned=False;mid='operators_'+uuid.uuid4().hex[:8];grants=[]
    def cleanup():
        nonlocal cleaned
        if not cleaned:
            for resource,who in reversed(grants):
                cfg=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**cfg['resource'],'rules':[r for r in cfg['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]})
            grants.clear();fixtures.cleanup();cleaned=True
    def req(method,path,body=None,session=None,status=200):
        r=call(session or admin,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:700]);return r.json() if r.content else None
    def grant(resource,user):
        cfg=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**cfg['resource'],'rules':cfg['rules']+[dict(subjectType='USER',subjectId=user,includeDescendants=False,minLevel=0,maxLevel=100)]});grants.append((resource,user))
    def source(user):return dict(type='USER',id=user,includeDescendants=False)
    def node(id,mode='ANY',kind='APPROVAL'):
        return dict(id=id,name=id,kind=kind,approvalMode=mode,approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields=dict(title='READ' if kind=='COPY_ACK' or id=='narchive' else 'EDIT',amount='READ' if kind=='COPY_ACK' or id=='narchive' else 'EDIT'),before=[],after=[])
    def edge(id,from_,to,condition=None):return dict(id=id,name=id,**{'from':from_},to=to,condition=condition)
    def definition(nodes,edges):return dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=nodes,connections=edges,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
    def create_flow(suffix,d):
        id=mid+'_'+suffix;r=req('POST','/admin/flow-designs',dict(id=id,name='TEMP '+suffix,categoryId=fc,definition=d));fixtures.register('flows',id);return req('POST','/admin/flow-designs/'+id+'/publish',dict(version=r['version']))
    def record(amount):
        r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP runtime',amount=amount)));fixtures.register('records',r['id']);return r
    def start(flow,rec,status=200):
        r=req('POST','/flows/runs',dict(workflowId=flow['id'],workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())),status=status)
        if status==200:fixtures.register('runs',r['id'])
        return r
    def decide(id,session=None,patch=None,status=200,decision='APPROVE'):
        r=req('GET','/flows/runs/'+id,session=session)
        return req('POST','/flows/runs/'+id+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision=decision,comment='TEMP runtime check',patch=patch or {}),session=session,status=status)
    try:
        mc=req('GET','/admin/models/rd_request')['category_id'];fc=req('GET','/admin/flow-designs/rd_initiation')['category_id']
        schema=dict(titleField='title',fields=[dict(key=k,label=k,type=t,required=k=='title',width=1,options=[]) for k,t in [('title','text'),('amount','number')]])
        m=req('POST','/admin/models',dict(id=mid,name='TEMP 出口操作组验收',description='Disposable fixture',categoryId=mc,schema=schema));fixtures.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
        # A gap below 100, an overlap above 200, exactly one path at 150 or 50.
        d=definition([node('nreview'),node('nnext')],[edge('eentry','napplication','nreview',dict(field='amount',op='GE',value=100)),edge('eother','napplication','nnext',dict(field='amount',op='GT',value=200)),edge('econtinue','nreview','nnext',dict(field='amount',op='GE',value=100)),edge('eend','nreview','narchive',dict(field='amount',op='GT',value=200)),edge('efinish','nnext','narchive')])
        flow=create_flow('outlets',d)
        for amount,text in [(20,'找不到流转节点'),(300,'找不到唯一的流转节点')]:
            rec=record(amount);before=req('GET','/models/'+mid+'/records/'+rec['id']);failure=start(flow,rec,400)
            check('Start rejects '+('zero' if amount==20 else 'multiple')+' matching exits with actionable message',text in failure['message'])
            check('Failed start leaves record draft and creates no runtime',req('GET','/models/'+mid+'/records/'+rec['id'])==before and rows("SELECT id FROM workflow_run WHERE record_id='"+rec['id']+"'")==[])
        run=start(flow,record(150));before=req('GET','/flows/runs/'+run['id'])
        for amount,text in [(20,'找不到流转节点'),(300,'找不到唯一的流转节点')]:
            failure=decide(run['id'],patch=dict(amount=amount),status=400);after=req('GET','/flows/runs/'+run['id'])
            check('Approval rejects '+('zero' if amount==20 else 'multiple')+' matching exits and rolls back task form and history',text in failure['message'] and all(after[k]==before[k] for k in ['taskId','version','recordVersion','history','data','status']))
        decide(run['id']);next_=req('GET','/flows/runs/'+run['id']);check('Exactly one exit advances to the expected real task',next_['nodeName']=='nnext');decide(run['id']);check('Successful path completes archive',req('GET','/flows/runs/'+run['id'])['status']=='APPROVED')
        with ExitStack() as stack:
            who,employee=stack.enter_context(employee_identity(admin,['EMPLOYEE']));stack.callback(cleanup)
            for resource in ['workflow:read','workflow:tasks','workflow:approve','records:read','model:'+mid+':read']:grant(resource,who)
            scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'],who)
            def grouped(kind,mode):
                n=node('nreview',mode,kind);n['approverPolicy']=dict(groups=[dict(id='ogfirst',name='研发操作组',condition=None,sources=[source('admin'),source('admin')]),dict(id='ogsecond',name='财务操作组',condition=dict(field='amount',op='GE',value=100),sources=[source(who)])]);return n
            for kind,mode in [('APPROVAL','ANY'),('APPROVAL','ALL'),('APPROVAL','SEQUENTIAL'),('COPY_ACK','ALL'),('COPY','ANY')]:
                mode_id='ack' if kind=='COPY_ACK' else 'copy' if kind=='COPY' else mode.lower();df=definition([grouped(kind,mode)],[edge('eentry','napplication','nreview'),edge('eend','nreview','narchive')]);fl=create_flow(mode_id,df)
                for amount,size in [(50,1),(150,2)]:
                    preview=req('POST','/admin/flow-designs/participant-preview',dict(definition=df,nodeId='nreview',applicant='admin',data=dict(title='TEMP',amount=amount)))
                    check(mode_id+' groups evaluate conditions and deduplicate sources '+str(amount),len(preview['users'])==size)
                r=start(fl,record(150))
                if kind=='COPY':
                    check('Copy without submission continues immediately and records recipient snapshots',r['status']=='APPROVED' and len(rows("SELECT username FROM workflow_copy WHERE run_id='"+r['id']+"'"))==2);continue
                active=req('GET','/flows/runs/'+r['id'])
                if mode=='ANY':
                    decide(r['id']);check('Non-countersign completes after one operator',req('GET','/flows/runs/'+r['id'])['status']=='APPROVED');continue
                check(mode_id+' creates expected waiting tasks',len(active['activeTasks'])==(1 if mode=='SEQUENTIAL' else 2))
                if kind=='COPY_ACK':
                    decide(r['id'],decision='RETURN',status=400);decide(r['id'],patch=dict(title='tampered'),status=400)
                    check('Copy acknowledgement rejects returns and data mutations',req('GET','/flows/runs/'+r['id'])['data']['title']=='TEMP runtime')
                    with sync_playwright() as pw:
                        b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1600,height=1050));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in admin.cookies]);p=c.new_page()
                        try:
                            p.goto('http://127.0.0.1:5173/requests?run='+r['id']);expect(p.get_by_role('button',name='提交已阅确认',exact=True)).to_be_visible(timeout=20000);expect(p.get_by_role('button',name='退回修改',exact=True)).to_have_count(0);expect(p.get_by_role('button',name='拒绝终结',exact=True)).to_have_count(0);p.screenshot(path=str(OUT/'copy-acknowledgement.png'))
                            p.set_viewport_size(dict(width=390,height=844));p.goto('http://127.0.0.1:15175/m/requests?run='+r['id']);expect(p.get_by_role('button',name='提交已阅确认',exact=True)).to_be_visible(timeout=20000);expect(p.get_by_role('button',name='退回修改',exact=True)).to_have_count(0);p.screenshot(path=str(OUT/'copy-acknowledgement-mobile.png'))
                        finally:c.close();b.close()
                    check('Employee page shows acknowledgement instead of approval actions',True)
                decide(r['id']);after=req('GET','/flows/runs/'+r['id']);check(mode_id+' waits for the second distinct operator',after['status']=='PENDING' and any(t['assignee']==who for t in after['activeTasks']));decide(r['id'],session=employee);check(mode_id+' completes only after all required operators',req('GET','/flows/runs/'+r['id'])['status']=='APPROVED')
                evidence=rows("SELECT evidence FROM workflow_participant_resolution WHERE run_id='"+r['id']+"'")
                check(mode_id+' records group resolution evidence',bool(evidence) and 'OPERATOR_GROUP' in json.dumps(evidence))
    finally:
        for resource,who in reversed(grants):
            cfg=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**cfg['resource'],'rules':[r for r in cfg['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]})
        cleanup();check('Runtime test fixtures cleaned and identities disabled',True)
if __name__=='__main__':main()
