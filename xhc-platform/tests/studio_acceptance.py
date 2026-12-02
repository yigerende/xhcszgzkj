"""V10/V11 integration: isolated local PostgreSQL, own tagged fixtures only."""
import json,uuid
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from category_fixtures import category_id
from smoke import ROOT,login,call,client,check,checks
from audit import sql,literal

def main():
    check('Isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');suffix=uuid.uuid4().hex[:8]
    mid='studio_'+suffix;fid='revision_'+suffix;menus=[];grants=[];shared_rules={}
    def req(method,path,body=None,session=admin,status=200):
        r=call(session,method,path,**({'json':body} if body is not None else {}))
        if r.status_code!=status:print(r.status_code,r.text[:350])
        check(method+' '+path+' => '+str(status),r.status_code==status)
        return r.json()
    def grant(id):
        r=req('GET','/api/admin/access/resources/'+id)['resource']
        req('PUT','/api/admin/access/resources/'+id,{**r,'rules':[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False},{'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False}]})
        grants.append(id)
    def menu(page=None,parent=None,url=None):
        body={'name':'STUDIO '+suffix,'kind':'SIDE_MENU' if parent else 'TOP_MENU','parentId':parent,'pageKey':page,'icon':'layers','sortOrder':90,'enabled':True,'minLevel':0,'description':'隔离验收夹具','linkUrl':url}
        id=req('POST','/api/admin/menus',body)['id'];menus.append(id);return req('GET','/api/admin/menus/'+id)
    def n(id,name):return {'id':id,'name':name,'approver':{'type':'USER','id':'admin','includeDescendants':False},'condition':None,'fields':{'title':'READ','notes':'EDIT'},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}
    try:
        schema={'titleField':'title','fields':[{'key':'title','label':'事项','type':'text','required':True,'width':1,'options':[]},{'key':'notes','label':'备注','type':'textarea','required':False,'width':2,'options':[]}]}
        req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':mid,'name':'STUDIO 台账 '+suffix,'description':'隔离验收','schema':schema})
        req('POST','/api/admin/models/'+mid+'/publish',{'version':1})
        for a in ['read','create','edit','delete']:grant('model:'+mid+':'+a)
        check('Published model in menu catalogue',any(p['key']=='model:'+mid for p in req('GET','/api/admin/menus/pages')['pages']))
        top=menu();bound=menu('model:'+mid,top['id']);path='/api/navigation/resolve?path='+bound['path']
        req('GET',path,session=employee,status=403)
        req('GET','/api/models/'+mid+'/records',session=employee,status=403)
        grant(top['id']);grant(bound['id']);req('GET',path,session=employee)
        req('GET','/api/models/'+mid,session=employee)
        edit=req('GET','/api/admin/menus/'+bound['id'])
        req('PUT','/api/admin/menus/'+bound['id'],{**edit,'enabled':False})
        req('GET','/api/models/'+mid+'/records',session=employee,status=403)
        edit=req('GET','/api/admin/menus/'+bound['id']);req('PUT','/api/admin/menus/'+bound['id'],{**edit,'enabled':True})
        link=menu('link',top['id'],'https://example.com/work?view=ledger')
        link2=menu('link',top['id'],'/ledger/'+mid)
        req('GET','/api/navigation/resolve?path='+link['path'])
        for url in ['javascript:alert(1)','data:text/html,hello','file:///C:/x','//evil.example','https://user:password@example.com','/api/auth/logout','/missing','https://example.com\\@evil.example','relative']:
            body=req('GET','/api/admin/menus/'+link['id']);req('PUT','/api/admin/menus/'+link['id'],{**body,'linkUrl':url},status=400)
        def record():return req('POST','/api/models/'+mid+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':{'title':'验收 '+suffix,'notes':'私密备注-'+suffix}},session=employee)
        ledger=record();req('GET','/api/models/'+mid+'/records/'+ledger['id'],status=404)
        ledger=req('PUT','/api/models/'+mid+'/records/'+ledger['id'],{'version':ledger['version'],'data':{'title':'已修改 '+suffix,'notes':'私密备注-'+suffix}},session=employee)
        req('POST','/api/models/'+mid+'/records/'+ledger['id']+'/archive',{'version':ledger['version']},session=employee)
        check('Ledger archive retained',req('GET','/api/models/'+mid+'/records/'+ledger['id'],session=employee)['archived'])
        definition={'modelId':mid,'modelVersion':1,'nodes':[n('nfirst','初审'),n('nsecond','复核')],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
        prefix='/api/admin/flow-designs/'+fid
        flow=req('POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'STUDIO 流程 '+suffix,'definition':definition})
        flow=req('POST',prefix+'/publish',{'version':flow['version']});grant('flow:'+fid+':start')
        def start(version=1,revision=0,status=200):
            r=record();return req('POST','/api/flows/runs',{'workflowId':fid,'workflowVersion':version,'workflowRevision':revision,'recordId':r['id'],'recordVersion':r['version'],'requestId':str(uuid.uuid4())},session=employee,status=status)
        def detail(run):return req('GET','/api/flows/runs/'+run['id'],session=employee)
        def decide(run,kind='APPROVE',snapshot=None,status=200):
            r=snapshot or req('GET','/api/flows/runs/'+run['id']);return req('POST','/api/flows/runs/'+run['id']+'/decision',{'version':r['version'],'recordVersion':r['recordVersion'],'taskId':r['taskId'],'decision':kind,'comment':'验收意见','patch':{}},status=status)
        completed=start();decide(completed);decide(completed)
        active=start();decide(active);old=req('GET','/api/flows/runs/'+active['id'])
        returned=start();decide(returned,'RETURN')
        changed=deepcopy(definition);changed['nodes'][1]['name']='修订后复核';changed['nodes'][1]['fields']['notes']='HIDDEN';changed['nodes'].append(n('nfinal','新增终审'))
        def save(d):
            f=req('GET',prefix);return req('PUT',prefix,{'version':f['version'],'name':f['name'],'definition':d})
        incompatible=deepcopy(changed);incompatible['nodes'].pop(1);flow=save(incompatible)
        impact=req('POST',prefix+'/revision-preview',{'version':flow['version'],'targetVersion':1})
        check('Deleted current node blocks revision',not impact['compatible'] and impact['blockers'])
        flow=save(changed)
        req('POST',prefix+'/revision-preview',{'version':flow['version'],'targetVersion':1},session=employee,status=403)
        impact=req('POST',prefix+'/revision-preview',{'version':flow['version'],'targetVersion':1})
        raced=start()
        req('POST',prefix+'/revise',{'version':flow['version'],'targetVersion':1,'token':impact['token'],'reason':'过期预检'},status=409)
        impact=req('POST',prefix+'/revision-preview',{'version':flow['version'],'targetVersion':1})
        body={'version':flow['version'],'targetVersion':1,'token':impact['token'],'reason':'补充终审并调整节点字段权限'}
        try:
            sql("CREATE FUNCTION studio_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:revise' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated studio test'; END IF; RETURN NEW; END $$; CREATE TRIGGER studio_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION studio_audit_fail();")
            req('POST',prefix+'/revise',body,status=503)
        finally:sql('DROP TRIGGER IF EXISTS studio_audit_fail ON audit_event; DROP FUNCTION IF EXISTS studio_audit_fail();')
        rolled=detail(active)
        check('Revision and engine migration rollback together',rolled['workflow_revision']==0 and rolled['taskId']==old['taskId'] and sql('SELECT count(*) FROM workflow_release_revision WHERE workflow_id='+literal(fid))=='0')
        flow=req('POST',prefix+'/revise',body)
        updated=req('GET','/api/flows/runs/'+active['id'])
        check('Active task uses revised configuration',updated['workflow_version']==1 and updated['workflow_revision']==1 and updated['nodeName']=='修订后复核' and 'notes' not in updated['data'])
        check('Completed instance retains old snapshot',detail(completed)['workflow_revision']==0 and len(detail(completed)['history'])==2)
        check('Previously completed decisions preserved',updated['history']==old['history'])
        decide(active,snapshot=old,status=409)
        check('Returned instance migrated',detail(returned)['workflow_revision']==1)
        start(revision=0,status=409);fresh=start(revision=1)
        flow=save({**definition,'nodes':[n('nnew','新版审批')]});flow=req('POST',prefix+'/publish',{'version':flow['version']})
        check('New business version',flow['published_version']==2)
        check('New publication does not migrate existing instance',detail(active)['workflow_version']==1 and detail(active)['workflow_revision']==1)
        newest=start(version=2);decide(newest);check('New request uses only V2 node',detail(newest)['status']=='APPROVED' and len(detail(newest)['history'])==1)
        decide(active);check('Active V1 follows revised future node',detail(active)['nodeName']=='新增终审');decide(active)
        r=detail(returned);req('POST','/api/flows/runs/'+r['id']+'/resubmit',{'version':r['version'],'recordVersion':r['recordVersion']},session=employee)
        for run in [returned,raced,fresh]:
            for _ in range(4):
                r=detail(run)
                if r['status']=='APPROVED':break
                decide(run)
            check('Revision sequence completes',detail(run)['status']=='APPROVED')
        history=req('GET',prefix+'/revisions');check('Append-only version and revision history',len(history)==3)
        # A real candidate change must update both engine assignment and current authorization.
        for resource in ['workflow:tasks','workflow:approve']:
            policy=req('GET','/api/admin/access/resources/'+resource)
            shared_rules[resource]=policy['rules']
            rule={'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False}
            rules=policy['rules'] if rule in policy['rules'] else [*policy['rules'],rule]
            req('PUT','/api/admin/access/resources/'+resource,{**policy['resource'],'rules':rules})
        reassigned=start(version=2)
        before=req('GET','/api/flows/runs/'+reassigned['id'])
        candidate_definition=deepcopy(flow['definition']);candidate_definition['nodes'][0]['approver']['id']='employee'
        flow=save(candidate_definition)
        impact=req('POST',prefix+'/revision-preview',{'version':flow['version'],'targetVersion':2})
        flow=req('POST',prefix+'/revise',{'version':flow['version'],'targetVersion':2,'token':impact['token'],'reason':'验收当前节点审批人替换'})
        req('GET','/api/flows/runs/'+reassigned['id'],status=404)
        after=detail(reassigned)
        check('New candidate gets current task',after['canApprove'] and after['taskId']==before['taskId'])
        check('Old candidate loses task',not any(r['id']==reassigned['id'] for r in req('GET','/api/flows/tasks')))
        req('POST','/api/flows/runs/'+after['id']+'/decision',{'version':after['version'],'recordVersion':after['recordVersion'],'taskId':after['taskId'],'decision':'APPROVE','comment':'修订后候选人验收','patch':{}},session=employee)
        check('New candidate completes revised run',detail(reassigned)['status']=='APPROVED')
        rows=json.loads(sql("SELECT coalesce(json_agg(e),'[]') FROM audit_event e WHERE resource_id="+literal(fid)))
        check('Revision has authoritative audit',any(e['action']=='flow:revise' and e['stage']=='BUSINESS' for e in rows))
        check('No private form text in audit',('私密备注-'+suffix) not in json.dumps(rows,ensure_ascii=False))
        # The dedicated model entry is an authorization boundary, even in the generic catalogue.
        bound=req('GET','/api/admin/menus/'+bound['id']);req('DELETE','/api/admin/menus/'+bound['id']+'?version='+str(bound['version']));menus.remove(bound['id'])
        req('GET','/api/models/'+mid+'/records',session=employee,status=403)
        check('Deleting menu preserves ledger data',sql('SELECT count(*) FROM model_record WHERE model_id='+literal(mid))!='0')
    finally:
        for resource,rules in shared_rules.items():
            current=call(admin,'GET','/api/admin/access/resources/'+resource)
            current.raise_for_status()
            restored=call(admin,'PUT','/api/admin/access/resources/'+resource,json={**current.json()['resource'],'rules':rules})
            restored.raise_for_status()
        for id in reversed(menus):
            r=call(admin,'GET','/api/admin/menus/'+id)
            if r.status_code==200:call(admin,'DELETE','/api/admin/menus/'+id,params={'version':r.json()['version']})
        for id in grants:
            if id.startswith('menu:'):continue
            r=call(admin,'GET','/api/admin/access/resources/'+id)
            if r.status_code==200:call(admin,'PUT','/api/admin/access/resources/'+id,json={**r.json()['resource'],'rules':[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False}]})
        out=ROOT/'docs/verification/studio';out.mkdir(parents=True,exist_ok=True)
        (out/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    print(str(len(checks))+' studio checks passed')

if __name__=='__main__':main()
