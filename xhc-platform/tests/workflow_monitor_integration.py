"""Intervention integration with sequential multi-instance and CRM atomic result handling."""
import json,uuid
from copy import deepcopy
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
from category_fixtures import category_id
OUT=ROOT/'docs/verification/workflow-monitoring';FIX=json.loads((OUT/'fixtures.json').read_text(encoding='utf8'))
a=e=None;saved={};active=[];trade=None
def req(method,path,body=None,user=None,status=200):
 r=call(user or a,method,path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print(path,r.status_code,r.text[:220],flush=True)
 check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
def monitor(id):return req('GET','/api/admin/flow-operations/monitor/'+id)
def intervene(id,action,status=200,**kw):
 r=monitor(id);return req('POST','/api/admin/flow-operations/monitor/'+id+'/interventions',dict(version=r['version'],recordVersion=r['recordVersion'],action=action,reason='Integration acceptance',requestId=str(uuid.uuid4()),**kw),status=status)
def publish(id,model,nodes,routing=None):
 d=dict(modelId=model,modelVersion=1,nodes=nodes,beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
 if routing is not None:d['routing']=routing
 req('POST','/api/admin/flow-designs',dict(id=id,name='MON-INTEGRATION '+id,categoryId=category_id('flows'),definition=d));req('POST','/api/admin/flow-designs/'+id+'/publish',dict(version=1))
def main():
 global a,e,trade
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');suffix=uuid.uuid4().hex[:8]
 for key in ['workflow:tasks','workflow:approve']:
  path='/api/admin/access/resources/'+key;x=req('GET',path);saved[key]=x
  req('PUT',path,{**x['resource'],'rules':x['rules']+[dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 def node(id,mode='ANY'):return dict(id=id,name=id,approver=dict(type='USER',id='admin',includeDescendants=False),approvalMode=mode,condition=None,fields=dict(title='READ',memo='EDIT',secret='HIDDEN'),before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
 fid='monseq_'+suffix;publish(fid,FIX['model'],[node('nfirst'),node('nseq','SEQUENTIAL'),node('nlast')],[dict(node=n) for n in ['nfirst','nseq','nlast']])
 rec=req('POST','/api/models/'+FIX['model']+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='MON sequence '+suffix,memo='test')))
 r=req('POST','/api/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));active.append(r['id'])
 intervene(r['id'],'JUMP',targetNode='nseq',operators=['employee','admin'],executeBefore=True)
 check('Sequential target starts only first chosen operator',len(monitor(r['id'])['tasks'])==1 and monitor(r['id'])['tasks'][0]['assignee']=='employee')
 for user,expected in [(e,'admin'),(a,None)]:
  d=req('GET','/api/flows/runs/'+r['id'],user=user);req('POST','/api/flows/runs/'+r['id']+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='Accepted',patch={}),user=user)
  actual=monitor(r['id'])['tasks'][0];check('Sequential next step '+str(expected),actual['assignee']==expected and actual['nodeId']==('nseq' if expected else 'nlast'))
 intervene(r['id'],'TERMINATE')
 # No-self approval policy still applies to explicit management candidates.
 denied='monpolicy_'+suffix;second=node('nblocked');second['approverPolicy']=dict(self='EXCLUDE',minLevel=0,maxLevel=100)
 publish(denied,FIX['model'],[node('nfirst'),second],[dict(node='nfirst'),dict(node='nblocked')])
 rec=req('POST','/api/models/'+FIX['model']+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='MON policy '+suffix)))
 r=req('POST','/api/flows/runs',dict(workflowId=denied,workflowVersion=1,recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));active.append(r['id']);intervene(r['id'],'JUMP',status=400,targetNode='nblocked',operators=['admin'],executeBefore=True);intervene(r['id'],'TERMINATE')
 # CRM result is distinct and recoverable by submitting a new business snapshot.
 req('POST','/api/admin/crm/approval-model')
 fid='moncrm_'+suffix;n=node('napprove');n['fields']={k:'READ' for k in ['title','kind','customer','amount','currency','summary']};publish(fid,'crm_approval',[n])
 trade=next(x for x in req('GET','/api/admin/crm/configs') if x['key']=='trade');data=deepcopy(trade['data']);data['workflows']['contracts']=fid
 req('PUT','/api/admin/crm/configs/trade',dict(version=trade['version'],data=data))
 customer=req('POST','/api/crm/records/customers',dict(name='MON CRM customer '+suffix,requestId=str(uuid.uuid4()),securityLevel=0,data=dict(level='B 重点客户')))
 contract=req('POST','/api/crm/records/contracts',dict(name='MON CRM contract '+suffix,requestId=str(uuid.uuid4()),securityLevel=0,customerId=customer['id'],data=dict(amount='100.00',currency='CNY')))
 path='/api/crm/records/contracts/'+contract['id'];contract=req('POST',path+'/submit',dict(version=contract['version'],requestId=str(uuid.uuid4()),reason='Monitor integration'));run=contract['approvals'][0]['run_id'];active.append(run)
 try:
  sql("CREATE FUNCTION monitor_crm_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='flow:monitor-terminate' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated'; END IF; RETURN NEW; END $$;CREATE TRIGGER monitor_crm_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION monitor_crm_audit_fail();")
  intervene(run,'TERMINATE',status=503)
 finally:sql('DROP TRIGGER IF EXISTS monitor_crm_audit_fail ON audit_event;DROP FUNCTION IF EXISTS monitor_crm_audit_fail();')
 check('CRM rollback shares workflow and audit transaction',req('GET',path)['status']=='待审批' and monitor(run)['status']=='PENDING')
 intervene(run,'TERMINATE');contract=req('GET',path);check('CRM distinguishes terminal management result',contract['status']=='已终止' and contract['approvals'][0]['status']=='TERMINATED')
 req('POST',path+'/transition',dict(version=contract['version'],requestId=str(uuid.uuid4()),status='已通过',reason='bypass'),status=409)
 contract=req('POST',path+'/submit',dict(version=contract['version'],requestId=str(uuid.uuid4()),reason='New snapshot after termination'));second=contract['approvals'][0]['run_id'];active.append(second)
 check('CRM reapplication creates new immutable approval',second!=run and contract['status']=='待审批');intervene(second,'TERMINATE')
 check('CRM catalogue exposes terminal state', '已终止' in next(c for c in req('GET','/api/crm/catalog') if c['key']=='contracts')['states'])
if __name__=='__main__':
 try:main()
 finally:
  if a:
   for id in active:
    r=call(a,'GET','/api/admin/flow-operations/monitor/'+id).json()
    if r.get('status') in ['PENDING','RETURNED']:intervene(id,'TERMINATE')
   if trade:
    current=next(x for x in call(a,'GET','/api/admin/crm/configs').json() if x['key']=='trade');call(a,'PUT','/api/admin/crm/configs/trade',json=dict(version=current['version'],data=trade['data']))
   for key,x in saved.items():
    path='/api/admin/access/resources/'+key;current=call(a,'GET',path).json();call(a,'PUT',path,json={**current['resource'],'rules':x['rules']})
  (OUT/'integration.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
  print(str(len(checks))+' checks recorded')
