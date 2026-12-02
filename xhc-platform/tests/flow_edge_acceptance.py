"""Additional workflow boundaries, isolated fixtures and exact policy restoration."""
import json,uuid
from copy import deepcopy
from category_fixtures import category_id
from smoke import ROOT,call,client,login,check,checks
from audit import sql,literal
from access_fixtures import revoked_role_permission

def req(s,m,p,b=None):return call(s,m,p,**({'json':b} if b is not None else {}))
def expect(label,r,status=200):
 if r.status_code!=status:print(r.status_code,r.text[:200])
 check(label,r.status_code==status);return r.json()

def main():
 check('Isolated database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 admin=login('admin');fid='edge_'+uuid.uuid4().hex[:9];p='/api/admin/flow-designs/'+fid
 baseline=expect('Read example workflow',req(admin,'GET','/api/admin/flow-designs/rd_project_approval'));d=deepcopy(baseline['definition'])
 f=expect('Create edge fixture',req(admin,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':'EDGE acceptance','definition':d}))
 for label,mutate in [('expression name',lambda x:x['nodes'][0].update(name='${danger}')),('null access',lambda x:x['nodes'][0]['fields'].update(project_name=None)),('null approver type',lambda x:x['nodes'][0]['approver'].update(type=None)),('null action',lambda x:x['nodes'][0].update(before=[None])),('null compare',lambda x:x['nodes'][1]['condition'].update(op=None))]:
  bad=deepcopy(d);mutate(bad);expect('Reject '+label,req(admin,'PUT',p,{'version':1,'name':'EDGE acceptance','definition':bad}),400)
 expect('Reject expression process name',req(admin,'PUT',p,{'version':1,'name':'${danger}','definition':d}),400)
 with revoked_role_permission(sql,'ADMIN','flows:publish'):expect('Publish authority enforced',req(admin,'POST',p+'/publish',{'version':1}),403)
 with revoked_role_permission(sql,'ADMIN','flows:write'):expect('Write authority enforced',req(admin,'PUT',p,{'version':1,'name':'EDGE acceptance','definition':d}),403)
 with revoked_role_permission(sql,'ADMIN','flows:read'):expect('Read authority enforced',req(admin,'GET',p),403)
 before=sql('SELECT count(*) FROM act_re_procdef')
 try:
  sql("CREATE FUNCTION flow_publish_test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:publish' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'test'; END IF; RETURN NEW; END $$; CREATE TRIGGER flow_publish_test_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION flow_publish_test_fail();")
  expect('Publication audit failure',req(admin,'POST',p+'/publish',{'version':1}),503)
 finally:sql('DROP TRIGGER IF EXISTS flow_publish_test_fail ON audit_event; DROP FUNCTION IF EXISTS flow_publish_test_fail();')
 check('Deployment and release rolled back',sql('SELECT count(*) FROM act_re_procdef')==before and req(admin,'GET',p).json()['published_version']==0)
 # Verify POSITION resolution using an existing position and restore admin membership via audited API.
 options=expect('Read directory options',req(admin,'GET','/api/admin/flow-designs/options'))
 u=next(u for u in req(admin,'GET','/api/admin/users').json() if u['username']=='admin');assigned=False
 def update_user(positions):
  current=next(u for u in req(admin,'GET','/api/admin/users').json() if u['username']=='admin')
  return req(admin,'PUT','/api/admin/users/admin',{'version':current['version'],'displayName':u['displayName'],'orgId':u['orgId'],'securityLevel':u['securityLevel'],'roles':u['roleIds'],'positions':positions})
 try:
  check('Existing position fixture available',bool(options['positions']));pos=options['positions'][0]['id']
  expect('Temporarily assign test position',update_user(list(set(u['positionIds']+[pos]))));assigned=True
  pd=deepcopy(d);pd['nodes'][0]['approver']={'type':'POSITION','id':pos,'includeDescendants':False}
  f=expect('Configure POSITION approver',req(admin,'PUT',p,{'version':f['version'],'name':'EDGE acceptance','definition':pd}));expect('Resolve POSITION candidate',req(admin,'POST',p+'/validate',{}))
  expect('Restore exact memberships',update_user(u['positionIds']));assigned=False
  if not u['positionIds']:expect('Removed position cannot publish',req(admin,'POST',p+'/publish',{'version':f['version']}),400)
 finally:
  if assigned:expect('Restore memberships on error',update_user(u['positionIds']))
 f=expect('Restore named approvers',req(admin,'PUT',p,{'version':f['version'],'name':'EDGE acceptance','definition':d}));f=expect('Publish fixture',req(admin,'POST',p+'/publish',{'version':f['version']}))
 rec=expect('Create admin test ledger',req(admin,'POST','/api/models/'+d['modelId']+'/records',{'schemaVersion':d['modelVersion'],'requestId':str(uuid.uuid4()),'data':{'project_name':'EDGE approval','customer':'not real','project_type':'自主研发','budget':120000,'background':'test only'}}))
 start={'workflowId':fid,'workflowVersion':1,'recordId':rec['id'],'recordVersion':rec['version'],'requestId':str(uuid.uuid4())}
 with revoked_role_permission(sql,'ADMIN','workflow:approve'):
  expect('No available approver blocks start',req(admin,'POST','/api/flows/runs',start),400)
  check('No partial start',sql('SELECT count(*) FROM workflow_run WHERE record_id='+literal(rec['id'])+'::uuid')=='0')
 r=expect('Start fixture run',req(admin,'POST','/api/flows/runs',start));path='/api/flows/runs/'+r['id']
 # Own-record approver must use node permissions too. Candidate revocation via subject directory.
 a=expect('Read self candidate task',req(admin,'GET',path));check('Self candidate readonly enforced',all(x['readOnly'] for x in a['schema']['fields']))
 def approve(r):return req(admin,'POST',path+'/decision',{'version':r['version'],'recordVersion':r['recordVersion'],'taskId':r['taskId'],'decision':'APPROVE','comment':'','patch':{}})
 expect('Advance to finance',approve(a));a=req(admin,'GET',path).json();check('Owner task hides customer too','customer' not in a['data'])
 expect('Complete edge workflow',approve(a))
 with revoked_role_permission(sql,'ADMIN','model:'+d['modelId']+':read'):expect('Revoked model hides owner approval',req(admin,'GET',path),403)
 print(str(len(checks))+' edge checks passed')
 (ROOT/'docs/verification/flows/edges.json').write_text(json.dumps({'flow':fid,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
