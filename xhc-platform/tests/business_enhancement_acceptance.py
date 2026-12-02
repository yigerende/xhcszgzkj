"""V12 live acceptance. Local isolated DB only; tagged business/audit fixtures retained."""
import json,uuid
from copy import deepcopy
from pathlib import Path
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal,events

def field(key,kind='text',required=False,**extra):
    return dict(key=key,label=key,type=kind,required=required,width=1,options=[],**extra)

def main():
    check('Isolated local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];src='ref_'+tag;mid='business_'+tag;bid='browser_'+tag;fid='businessflow_'+tag
    saved={};runs=[]
    def req(method,path,body=None,session=a,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:350],flush=True)
        check(method+' '+path+' = '+str(status),r.status_code==status)
        return r.json()
    def grant(resource,users,preserve=False):
        p='/api/admin/access/resources/'+resource;x=req('GET',p)
        if preserve and resource not in saved:saved[resource]=x
        return req('PUT',p,{**x['resource'],'rules':[{'subjectType':'ROLE' if u=='ADMIN' else 'USER','subjectId':u,'minLevel':0,'maxLevel':100,'includeDescendants':False} for u in users]})
    def model(id,schema):
        req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':id,'name':'验收 '+id,'description':'隔离自动验收，非真实业务数据','schema':schema});req('POST','/api/admin/models/'+id+'/publish',{'version':1})
        for op in ['read','create','edit','delete']:grant('model:'+id+':'+op,['ADMIN','employee'])
    def create(data,session=e,draft=False,id=mid):return req('POST','/api/models/'+id+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':data,'draft':draft},session)
    def get(r,session=e):return req('GET','/api/flows/runs/'+r['id'],session=session)
    def op(r,action,reason='验收原因',recipient=None,session=e,status=200):return req('POST','/api/flows/runs/'+r['id']+'/'+action,{'version':r['version'],'recordVersion':r['recordVersion'],'reason':reason,'recipient':recipient},session,status)
    def decide(r,decision='APPROVE',session=a,status=200):return req('POST','/api/flows/runs/'+r['id']+'/decision',{'version':r['version'],'recordVersion':r['recordVersion'],'taskId':r['taskId'],'decision':decision,'comment':'验收审批意见','patch':{}},session,status)
    def start(record):
        r=req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'workflowRevision':0,'recordId':record['id'],'recordVersion':record['version'],'requestId':str(uuid.uuid4())},e);runs.append(r['id']);return r
    try:
        model(src,{'titleField':'title','fields':[field('title',required=True),field('code')]})
        source=create({'title':'验收客户-'+tag,'code':'C001'},a,id=src)
        config={'modelId':src,'modelVersion':1,'labelField':'title','columns':['title','code'],'searchFields':['title','code'],'conditions':[],'pageSize':10}
        req('POST','/api/admin/browsers',{'id':bid,'name':'验收客户浏览框','version':0,'enabled':True,'definition':config})
        req('GET','/api/browsers/'+bid+'/records?version=1',session=e,status=403)
        grant('browser:'+bid+':use',['ADMIN','employee'])
        check('Browser source record owner scope',req('GET','/api/browsers/'+bid+'/records?version=1',session=e)['total']==0)
        scope=req('POST','/api/admin/model-security/'+src+'/scopes',{'operation':'read','scope':'ALL'})['resourceId'];grant(scope,['employee'])
        lookup=req('GET','/api/browsers/'+bid+'/records?version=1&q=C001',session=e);check('Browser shared authorized source',lookup['total']==1 and lookup['items'][0]['id']==source['id'])
        # Browser versions are immutable while current enabled state gates every query.
        req('POST','/api/admin/browsers',{'id':bid,'name':'验收客户浏览框','version':1,'enabled':False,'definition':config})
        req('GET','/api/browsers/'+bid+'/records?version=1',session=e,status=404)
        req('POST','/api/admin/browsers',{'id':bid,'name':'验收客户浏览框','version':2,'enabled':True,'definition':{**config,'columns':['title']}})
        check('Pinned browser version keeps original columns',len(req('GET','/api/browsers/'+bid+'/records?version=1',session=e)['columns'])==2)
        check('New browser version exposes new columns',len(req('GET','/api/browsers/'+bid+'/records?version=3',session=e)['columns'])==1)
        source_policy=req('POST','/api/admin/model-security/'+src+'/fields',{'field':'code'});grant(source_policy['read_resource'],['ADMIN'])
        req('GET','/api/browsers/'+bid+'/records?version=1&q=C001',session=e,status=403)
        grant(source_policy['read_resource'],['ADMIN','employee'])
        req('POST','/api/admin/browsers',{'id':bid,'name':'invalid','version':3,'enabled':True,'definition':{**config,'sql':'select *'}},status=400)
        schema={'titleField':'title','columns':2,'fields':[field('title',required=True),field('section','section'),field('customer','browser',True,config={'browserId':bid,'version':1,'multiple':False}),field('person','person'),field('department','department'),field('files','attachment'),field('items','subtable',True,config={'fields':[field('product',required=True),field('qty','number',True),field('price','money',True),field('amount','money',calculation={'op':'MULTIPLY','left':'qty','right':'price','scale':2})]}),field('total','money',calculation={'op':'SUM','table':'items','field':'amount','scale':2}),field('secret')], 'view':{'columns':[{'field':'customer','width':200},{'field':'total','width':140},{'field':'secret','width':140}],'filters':['title','secret'],'sort':'total','direction':'DESC'}}
        model(mid,schema)
        upload=call(e,'POST','/api/files',files={'file':('test-'+tag+'.txt',b'acceptance-file','text/plain')});check('Attachment upload',upload.status_code==200);file=upload.json()
        org=req('GET','/api/auth/me',session=e)['orgId']
        data={'title':'验收订单 '+tag,'customer':[{'id':source['id'],'label':'forged label'}],'person':{'id':'employee','label':'forged'},'department':{'id':org,'label':'forged'},'files':[file],'items':[{'product':'测试芯片','qty':3,'price':12.35,'amount':999},{'product':'测试样品','qty':2,'price':1.01}],'total':999,'secret':'PRIVATE-'+tag}
        r=create(data);check('Server calculates decimal totals',r['data']['total']==39.07 and r['data']['items'][0]['amount']==37.05)
        check('Server replaces reference labels',r['data']['customer'][0]['label']==source['data']['title'] and r['data']['person']['label']!='forged')
        bad=deepcopy(data);bad['customer'][0]['id']=str(uuid.uuid4());req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':bad},e,400)
        req('GET','/api/models/'+mid+'/records/'+r['id'],session=a,status=404)
        check('Unlinked attachment private',call(a,'GET','/api/files/'+file['id']).status_code==404)
        check('Owner linked attachment',call(e,'GET','/api/files/'+file['id']+'?record='+r['id']).content==b'acceptance-file')
        draft=create({},draft=True);check('Incomplete draft saved',draft['data']['title'] is None)
        req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{}},e,400)
        readscope=req('POST','/api/admin/model-security/'+mid+'/scopes',{'operation':'read','scope':'SPECIFIED','departmentId':org})['resourceId'];grant(readscope,['ADMIN'])
        ar=req('GET','/api/models/'+mid+'/records/'+r['id']);req('PUT','/api/models/'+mid+'/records/'+r['id'],{'version':ar['version'],'data':ar['data']},status=404)
        shared_row=next(x for x in req('GET','/api/models/'+mid+'/records')['items'] if x['id']==r['id']);check('Read scope does not advertise edit/archive',not shared_row['can_edit'] and not shared_row['can_archive'])
        editscope=req('POST','/api/admin/model-security/'+mid+'/scopes',{'operation':'edit','scope':'SPECIFIED','departmentId':org})['resourceId'];grant(editscope,['ADMIN'])
        r=req('PUT','/api/models/'+mid+'/records/'+r['id'],{'version':ar['version'],'data':{**ar['data'],'title':'共享编辑 '+tag}})
        policies=req('POST','/api/admin/model-security/'+mid+'/fields',{'field':'secret'});grant(policies['read_resource'],['ADMIN'])
        visible=req('GET','/api/models/'+mid+'/records/'+r['id'],session=e);check('Hidden field removed from detail and filter metadata','secret' not in visible['data'] and 'secret' not in visible['schema']['view']['filters'])
        req('GET','/api/models/'+mid+'/records?filters='+__import__('urllib.parse',fromlist=['quote']).quote(json.dumps({'secret':'PRIVATE-'+tag})),session=e,status=400)
        grant('records:export',['ADMIN','employee'],True)
        exported=call(e,'GET','/api/models/'+mid+'/export');check('Export hides protected values',exported.status_code==200 and 'PRIVATE-' not in exported.text)
        check('CSV exports configured column values and reference labels','39.07' in exported.text and source['data']['title'] in exported.text)
        bad={**visible['data'],'secret':'changed'};req('PUT','/api/models/'+mid+'/records/'+r['id'],{'version':r['version'],'data':bad},e,403)
        definition={'modelId':mid,'modelVersion':1,'nodes':[{'id':'napprove','name':'验收审批','approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{f['key']:'READ' for f in schema['fields']},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
        req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'验收业务审批 '+tag,'definition':definition});req('POST','/api/admin/flow-designs/'+fid+'/publish',{'version':1});grant('flow:'+fid+':start',['ADMIN','employee'])
        # Draft may be edited with protected values omitted; successful submit validates completeness.
        req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':1,'workflowRevision':0,'recordId':draft['id'],'recordVersion':draft['version'],'requestId':str(uuid.uuid4())},e,400)
        check('Direct start options',any(x['id']==fid for x in req('GET','/api/flows/start-options',session=e)))
        flow=start(r);approval=get(flow,a)
        check('Approver attachment uses run context',call(a,'GET','/api/files/'+file['id']+'?run='+flow['id']).content==b'acceptance-file')
        grant('workflow:copy',['ADMIN','employee'],True);op(flow,'copy',recipient='admin');check('Copy is listed',any(x['id']==flow['id'] for x in req('GET','/api/flows/copies')))
        op(flow,'withdraw');withdrawn=get(flow);check('Withdraw reason retained',withdrawn['status']=='WITHDRAWN' and withdrawn['operations'][-1]['reason']=='验收原因')
        res=req('POST','/api/flows/runs/'+flow['id']+'/resubmit',{'version':withdrawn['version'],'recordVersion':withdrawn['recordVersion']},e)
        approval=get(res,a);decide(approval,'REJECT');rejected=get(res);check('Reject terminal',rejected['status']=='REJECTED' and not rejected['canResubmit'])
        req('POST','/api/flows/runs/'+flow['id']+'/resubmit',{'version':rejected['version'],'recordVersion':rejected['recordVersion']},e,409)
        copy_detail=get(flow,a);check('Former approver sees explicit copy snapshot only',copy_detail['copied'] and not copy_detail['canApprove'])
        file_policy=req('POST','/api/admin/model-security/'+mid+'/fields',{'field':'files'});grant(file_policy['read_resource'],['employee'])
        check('Copy applies recipient current field visibility','files' not in get(flow,a)['data'])
        check('Hidden copied attachment cannot download',call(a,'GET','/api/files/'+file['id']+'?run='+flow['id']).status_code==404)
        grant(file_policy['read_resource'],['ADMIN','employee'])
        rr=req('GET','/api/models/'+mid+'/records/'+r['id'],session=e);req('PUT','/api/models/'+mid+'/records/'+r['id'],{'version':rr['version'],'data':rr['data']},e,409)
        # Restore visibility only for creating a new test record; restrict again after persistence.
        grant(policies['read_resource'],['ADMIN','employee']);second=create(data);flow2=start(second)
        for p in ['workflow:tasks','workflow:approve','workflow:transfer']:grant(p,['ADMIN','employee'],True)
        ar=get(flow2,a);op(ar,'transfer',recipient='employee',session=a);req('GET','/api/flows/runs/'+flow2['id'],session=a,status=404)
        assigned=get(flow2);check('Transfer assigns target',assigned['canApprove']);decide(assigned,session=e);check('Transferred approval ends',get(flow2)['status']=='APPROVED')
        inbox=req('GET','/api/messages',session=e);check('Employee receives result messages',any(x['target_id']==flow2['id'] for x in inbox['items']))
        msg=next(x for x in inbox['items'] if x['target_id']==flow2['id']);req('POST','/api/messages/'+msg['id']+'/read',session=a,status=404);req('POST','/api/messages/'+msg['id']+'/read',session=e);req('POST','/api/messages/'+msg['id']+'/read',session=e)
        announcement={'title':'验收通知 '+tag,'body':'仅用于隔离验收','recipients':['employee'],'requestId':str(uuid.uuid4())};req('POST','/api/admin/messages/announce',announcement);req('POST','/api/admin/messages/announce',announcement);req('POST','/api/admin/messages/announce',{**announcement,'body':'changed'},status=409)
        check('Announcement exactly once',sql('SELECT count(*) FROM notification_job WHERE dedup_key LIKE '+literal('%'+announcement['requestId']+':%'))=='1')
        job=json.loads(sql('SELECT json_agg(x) FROM (SELECT id,status,attempts FROM notification_job WHERE dedup_key LIKE '+literal('%'+announcement['requestId']+':%')+') x'))[0];req('POST','/api/admin/messages/'+job['id']+'/retry');check('Delivered retry no duplicate',sql('SELECT count(*) FROM inbox_message WHERE id='+literal(job['id'])+'::uuid')=='1')
        rule=next(x for x in req('GET','/api/admin/messages')['rules'] if x['event']=='COPY');req('PUT','/api/admin/messages/rules/COPY',{'version':rule['version'],'enabled':False});req('PUT','/api/admin/messages/rules/COPY',{'version':rule['version'],'enabled':True},status=409);op(get(flow2),'copy',recipient='admin');check('Disabled rule durably suppresses subsequent notification',sql("SELECT status FROM notification_job WHERE dedup_key="+literal('copy:'+flow2['id']+':admin'))=='SUPPRESSED');req('PUT','/api/admin/messages/rules/COPY',{'version':rule['version']+1,'enabled':rule['enabled']})
        check('Business audits omit raw fields',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE "+literal('%PRIVATE-'+tag+'%'))=='0')
        # Controlled failure proves both message and business persistence roll back.
        try:
            sql("CREATE FUNCTION business_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='message:enqueue' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated audit failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER business_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION business_test_audit_fail();")
            payload={**announcement,'title':'ROLLBACK '+tag,'requestId':str(uuid.uuid4())};req('POST','/api/admin/messages/announce',payload,status=503)
            check('Failed audit rolls back notification',sql('SELECT count(*) FROM notification_job WHERE dedup_key LIKE '+literal('%'+payload['requestId']+':%'))=='0')
        finally:sql('DROP TRIGGER IF EXISTS business_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS business_test_audit_fail();')
    finally:
        for id in runs:
            try:
                ar=req('GET','/api/flows/runs/'+id,session=e)
                if ar['status']=='PENDING':
                    for session in [a,e]:
                        candidate=call(session,'GET','/api/flows/runs/'+id)
                        if candidate.status_code==200 and candidate.json().get('canApprove'):decide(candidate.json(),'REJECT',session);break
            except Exception:pass
        for id,x in saved.items():
            current=req('GET','/api/admin/access/resources/'+id)['resource'];req('PUT','/api/admin/access/resources/'+id,{**current,'rules':x['rules']})
        # Retain labelled configuration/history, remove the temporary employee grants.
        for model_id in [src,mid]:
            for action in ['read','create','edit','delete']:grant('model:'+model_id+':'+action,['ADMIN'])
        grant('flow:'+fid+':start',['ADMIN']);grant('browser:'+bid+':use',['ADMIN'])
        report={'checks':checks,'passed':sum(c['passed'] for c in checks),'total':len(checks),'fixtures':{'model':mid,'browser':bid,'workflow':fid}}
        dest=ROOT/'docs/verification/business-enhancement';dest.mkdir(parents=True,exist_ok=True);(dest/'api-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
