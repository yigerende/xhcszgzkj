"""Real Flowable multi-instance and dynamic participant acceptance; isolated local only."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal

def main():
    check('isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];mid='engine_'+tag;fid='engineflow_'+tag;saved={};runs=[];relations={}
    def req(method,path,body=None,session=a,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:500],flush=True)
        check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
    def grant(id,users,preserve=False):
        p='/api/admin/access/resources/'+id;x=req('GET',p)
        if preserve:saved.setdefault(id,x)
        req('PUT',p,{**x['resource'],'rules':[{'subjectType':'ROLE' if u=='ADMIN' else 'USER','subjectId':u,'minLevel':0,'maxLevel':100,'includeDescendants':False} for u in users]})
    def relation(kind,id,person):
        rows=req('GET','/api/admin/reporting-relations')[kind];x=next(x for x in rows if x['username' if kind=='users' else 'id']==id)
        relations.setdefault((kind,id),x['manager_username' if kind=='users' else 'leader_username'])
        return req('PUT','/api/admin/reporting-relations/'+kind+'/'+id,{'version':x['version'],'person':person})
    field=lambda key,type='text':dict(key=key,label=key,type=type,required=key=='title',width=1,options=[])
    schema={'titleField':'title','fields':[field('title'),field('amount','money'),field('person','person'),field('department','department')]}
    source=lambda type,id='',**kw:dict(type=type,id=id,includeDescendants=False,**kw)
    node={'id':'nreview','name':'引擎增强验收','approver':source('USER','admin'),'condition':None,'fields':{f['key']:'READ' for f in schema['fields']},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT'],'approvalMode':'ALL','approverPolicy':{'additionalSources':[source('USER','employee')],'self':'ALLOW'}}
    definition={'modelId':mid,'modelVersion':1,'nodes':[node],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    def detail(run,session=a,task=None):return req('GET','/api/flows/runs/'+run['id']+('?taskId='+task if task else ''),session=session)
    def decide(run,decision='APPROVE',session=a):return req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':decision,'comment':'引擎验收','patch':{}},session)
    def start(flow):
        record=req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'引擎验收 '+tag,'amount':8000,'person':{'id':'employee','label':'employee'},'department':{'id':org,'label':org}}},e)
        run=req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':flow['published_version'],'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())},e);runs.append(run);return run
    def publish(flow,d):
        flow=req('PUT','/api/admin/flow-designs/'+fid,{'version':flow['version'],'name':'引擎验收 '+tag,'definition':d});return req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']})
    try:
        req('GET','/api/admin/reporting-relations',session=e,status=403)
        for p in ['workflow:tasks','workflow:approve','workflow:transfer','workflow:withdraw']:grant(p,['ADMIN','employee'],True)
        org=req('GET','/api/auth/me',session=e)['orgId'];relation('users','employee','admin');relation('departments',org,'admin')
        admin=next(x for x in req('GET','/api/admin/reporting-relations')['users'] if x['username']=='admin')
        req('PUT','/api/admin/reporting-relations/users/admin',{'version':admin['version'],'person':'employee'},status=400)
        req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'引擎验收 '+tag,'description':'隔离引擎验收，非真实业务','schema':schema});req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
        for op in ['read','create','edit','delete']:grant('model:'+mid+':'+op,['ADMIN','employee'])
        flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'引擎验收 '+tag,'definition':definition});flow=req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']});grant('flow:'+fid+':start',['ADMIN','employee'])
        def preview(src,policy=None,data=None):
            d=deepcopy(definition);d['nodes'][0]['approver']=src;d['nodes'][0]['approverPolicy']=policy or {}
            return req('POST','/api/admin/flow-designs/participant-preview',{'definition':d,'nodeId':'nreview','applicant':'employee','data':data or {'person':{'id':'employee'},'department':{'id':org},'amount':8000}})
        for src,expected in [(source('APPLICANT'),['employee']),(source('MANAGER',level=1),['admin']),(source('DEPARTMENT_HEAD'),['admin']),(source('FORM_PERSON',field='person'),['employee']),(source('FORM_PERSON_MANAGER',field='person',level=1),['admin']),(source('FORM_PERSON_DEPARTMENT_HEAD',field='person'),['admin']),(source('FORM_DEPARTMENT_HEAD',field='department'),['admin']),(source('REGISTERED','RECORD_OWNER'),['employee'])]:
            check(src['type']+' resolution',preview(src)['users']==expected)
        check('self replacement',preview(source('APPLICANT'),{'self':'MANAGER'})['users']==['admin'])
        check('self exclusion blocks',preview(source('APPLICANT'),{'self':'EXCLUDE'})['blocked'])
        fallback=preview(source('APPLICANT'),{'self':'EXCLUDE','fallback':source('USER','admin')});check('explicit fallback',fallback['fallbackUsed'] and fallback['users']==['admin'])
        matrix=source('MATRIX',rows=[{'conditions':[{'field':'amount','op':'GE','value':5000}],'source':source('USER','admin')},{'conditions':[],'source':source('USER','employee')}]);check('matrix numeric branch',preview(matrix)['users']==['admin']);check('matrix default branch',preview(matrix,data={'amount':1})['users']==['employee'])
        run=start(flow);ar=detail(run);er=detail(run,e);check('ALL creates two real tasks',len(ar['activeTasks'])==2 and ar['taskId']!=er['taskId'])
        check('pre-action once per node',len([x for x in ar['actions'] if x['node_id']=='nreview' and x['phase']=='BEFORE'])==1)
        decide(ar);er=detail(run,e);check('ALL first vote stays pending',er['status']=='PENDING' and len(er['activeTasks'])==1);decide(er,session=e);done=detail(run,e);check('ALL last vote completes',done['status']=='APPROVED' and len(done['history'])==2)
        check('post-action once per node',len([x for x in done['actions'] if x['node_id']=='nreview' and x['phase']=='AFTER'])==1)
        run=start(flow);decide(detail(run),'RETURN');returned=detail(run,e);check('return cancels sibling tasks',returned['status']=='RETURNED' and len(returned['activeTasks'])==1)
        resumed=req('POST','/api/flows/runs/'+run['id']+'/resubmit',{'version':returned['version'],'recordVersion':returned['recordVersion']},e);check('resubmit recreates both tasks',len(resumed['activeTasks'])==2);decide(detail(run),'REJECT');check('rejection cancels all',detail(run,e)['status']=='REJECTED')
        run=start(flow);ar=detail(run);req('POST','/api/flows/runs/'+run['id']+'/transfer',{'version':ar['version'],'recordVersion':ar['recordVersion'],'taskId':ar['taskId'],'reason':'会签转办验收','recipient':'employee'});er=detail(run,e);ids=[t['taskId'] for t in er['activeTasks']];check('two tasks assigned same user remain distinct',all(t['assignee']=='employee' for t in er['activeTasks']))
        decide(detail(run,e,ids[1]),session=e);decide(detail(run,e,ids[0]),session=e);check('transferred tasks both required',detail(run,e)['status']=='APPROVED')
        d=deepcopy(definition);d['nodes'][0]['approvalMode']='SEQUENTIAL';flow=publish(flow,d);run=start(flow);ar=detail(run);check('sequential first person only',len(ar['activeTasks'])==1 and ar['activeTasks'][0]['assignee']=='admin');decide(ar);er=detail(run,e);check('sequential next person',er['canApprove'] and er['activeTasks'][0]['assignee']=='employee');decide(er,session=e)
        d['nodes'][0]['approvalMode']='ANY';flow=publish(flow,d);run=start(flow);ar=detail(run);check('ANY has one candidate task',len(ar['activeTasks'])==1);decide(ar);check('ANY one decision finishes',detail(run,e)['status']=='APPROVED')
        d['nodes'][0]['approver']=source('MANAGER',level=1);d['nodes'][0].pop('approverPolicy');flow=publish(flow,d);run=start(flow);check('runtime manager task',detail(run)['canApprove']);decide(detail(run))
        d=deepcopy(definition);flow=publish(flow,d);run=start(flow);d['nodes'][0]['name']='会签修订新名称';draft=req('PUT','/api/admin/flow-designs/'+fid,{'version':flow['version'],'name':'引擎验收 '+tag,'definition':d});impact=req('POST','/api/admin/flow-designs/'+fid+'/revision-preview',{'version':draft['version'],'targetVersion':flow['published_version']});check('same-mode MI migration preflight',impact['compatible']);flow=req('POST','/api/admin/flow-designs/'+fid+'/revise',{'version':draft['version'],'targetVersion':flow['published_version'],'token':impact['token'],'reason':'会签保留人员修订'});ar=detail(run);check('MI revision retains both tasks',len(ar['activeTasks'])==2 and all(t['nodeName']=='会签修订新名称' for t in ar['activeTasks']));decide(ar);decide(detail(run,e),session=e)
        # History sources must use actual current-round handlers after return/resubmit.
        d=deepcopy(definition);first=d['nodes'][0];first['approvalMode']='ANY';first.pop('approverPolicy',None);first['approver']=source('FORM_PERSON',field='person')
        second=deepcopy(first);second['id']='nprevious';second['name']='历史实际办理人';second['approver']=source('PREVIOUS_HANDLER','nreview',historyMode='CURRENT_ROUND');d['nodes'].append(second)
        flow=publish(flow,d);run=start(flow);decide(detail(run,e),session=e);second_view=detail(run,e);check('current round previous actual employee',second_view['canApprove']);decide(second_view,'RETURN',e)
        rec=req('GET','/api/models/'+mid+'/records/'+run['record_id'],session=e);req('PUT','/api/models/'+mid+'/records/'+rec['id'],{'version':rec['version'],'data':{**rec['data'],'person':{'id':'admin','label':'admin'}}},e)
        returned=detail(run,e);req('POST','/api/flows/runs/'+run['id']+'/resubmit',{'version':returned['version'],'recordVersion':returned['recordVersion']},e);decide(detail(run));check('old round employee excluded',not detail(run,e)['canApprove'] and detail(run)['canApprove']);decide(detail(run))
        d['nodes'][1]['approver']=source('PREVIOUS_HANDLER_MANAGER','nreview',level=1);flow=publish(flow,d);run=start(flow);decide(detail(run,e),session=e);check('previous actual handler manager resolved',detail(run)['canApprove']);decide(detail(run))
        check('resolution audit exists',int(sql("SELECT count(*) FROM audit_event WHERE action='flow:participants' AND stage='BUSINESS' AND resource_id="+literal(run['id'])))>=1)
    finally:
        for run in runs:
            r=call(e,'GET','/api/flows/runs/'+run['id'])
            if r.status_code!=200 or r.json()['status']!='PENDING':continue
            for session in [a,e]:
                d=call(session,'GET','/api/flows/runs/'+run['id'])
                if d.status_code==200 and d.json().get('canApprove'):decide(d.json(),'REJECT',session);break
        for (kind,id),person in relations.items():relation(kind,id,person)
        for id,old in saved.items():
            current=req('GET','/api/admin/access/resources/'+id);req('PUT','/api/admin/access/resources/'+id,{**current['resource'],'rules':old['rules']})
        out=ROOT/'docs/verification/engine-enhancement';out.mkdir(parents=True,exist_ok=True);(out/'participants.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
        (ROOT/'.local/engine-enhancement-fixture.json').write_text(json.dumps({'model':mid,'flow':fid}),encoding='utf-8')

if __name__=='__main__':main()
