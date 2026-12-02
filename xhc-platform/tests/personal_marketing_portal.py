"""Approved orders and registered receipts reach personal portal, then exact cleanup."""
import json,uuid,sys
from decimal import Decimal
from smoke import ROOT,login,call
from research_test_identity import employee_identity
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import tx,event,values,rows
OUT=ROOT/'docs/verification/flow-density-research';a=None;crm=[];fx=FixtureCleanup();checks=[]
pid=json.loads((ROOT/'.local/marketing-personal-20261110-receipt.json').read_text('utf-8'))['portal']
tag='MY-MARKETING-'+uuid.uuid4().hex[:8]
def req(m,p,b=None,s=None,status=200):
 r=call(s or a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==status,(p,r.status_code,r.text[:250]);return r.json() if r.content else {}
def check(name,ok):checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
def create(kind,data,s=None,customer=None):
 r=req('POST','/crm/records/'+kind,dict(requestId=str(uuid.uuid4()),name=tag+' '+kind+' '+str(len(crm)),securityLevel=0,customerId=customer['id'] if customer else None,data=data),s=s);crm.append(r['id']);return r
def approve(r,s,reviewer):
 r=req('POST','/crm/records/orders/'+r['id']+'/submit',dict(requestId=str(uuid.uuid4()),version=r['version'],reason='个人经营同源验收'),s=s)
 run=r['approvals'][0]['run_id'];fx.register('runs',run)
 d=req('GET','/flows/runs/'+run,s=reviewer)
 fx.register('records',rows("SELECT record_id FROM workflow_run WHERE id='"+run+"'")[0]['record_id'])
 req('POST','/flows/runs/'+run+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='临时个人经营联调通过',patch={}),s=reviewer)
 return req('GET','/crm/records/orders/'+r['id'],s=s)
def kpis(s):return req('GET','/portal/'+pid+'/analytics/personal_kpis?from=2026-01-01&to=2026-12-31',s=s)['metrics']
def main(uid,employee,reviewer,other):
 c=create('customers',dict(level='B 重点客户'),employee);c2=create('customers',dict(level='B 重点客户'),other)
 product=create('products',dict(sku=tag,unit='片',price=10,currency='CNY',tax_rate=0))
 o=create('orders',dict(currency='CNY',expected_date='2026-11-30',items=[dict(product=product['id'],quantity=3,price=10,discount=0,tax=0)]),employee,c)
 check('Draft orders are excluded from approved-order KPI',kpis(employee)[0]['recordCount']==0)
 o=approve(o,employee,reviewer)
 o2=create('orders',dict(currency='CNY',expected_date='2026-11-30',items=[dict(product=product['id'],quantity=8,price=10,discount=0,tax=0)]),other,c2);approve(o2,other,reviewer)
 receivable=create('receivables',dict(order=o['id'],amount=40,currency='CNY',due_date='2026-11-30'),employee,c)
 create('receivables',dict(order=o2['id'],amount=100,currency='CNY',due_date='2026-11-30'),other,c2)
 create('payments',dict(receivable=receivable['id'],amount=12,currency='CNY',paid_date='2026-11-10'),customer=c)
 own=kpis(employee);second=kpis(other)
 check('Approved CRM order flows into own KPI',Decimal(str(own[0]['value']))==30 and own[0]['recordCount']==1)
 check('Other salesperson order remains isolated',Decimal(str(second[0]['value']))==80 and second[0]['recordCount']==1)
 check('Finance-entered receipt reduces source salesperson balance',Decimal(str(own[1]['value']))==28 and Decimal(str(second[1]['value']))==100)
 check('Unconnected responsibility inventory is pending, not zero',own[2]['status']=='PENDING' and own[2]['value'] is None)
 for w in ['my_inventory','my_performance','my_target']:
  r=req('GET','/portal/'+pid+'/records/'+w,s=employee);check('Authorized own model detail '+w,r['pageSize']==10)
 for size in [10,50,100,1000]:
  r=req('GET','/crm/records/orders?tab=mine&pageSize='+str(size),s=employee);check('Own CRM list pagination '+str(size),len(r['items'])==1 and r['items'][0]['id']==o['id'] and r['pageSize']==size)
 req('GET','/portal/'+pid+'/analytics/personal_kpis?from=2026-01-01&to=2026-12-31&person=admin',s=employee,status=400)
 check('Personal page rejects alternate-person parameter',True)
 req('GET','/crm/records/orders/'+o2['id'],s=employee,status=404);check('Direct other-person record is denied',True)
 check('Personal reads leave audit records',rows("SELECT count(*) n FROM audit_event WHERE actor='"+uid+"' AND action='portal:read'")[0]['n']>0)
if __name__=='__main__':
 a=login('admin')
 try:
  with employee_identity(a,roles=['EMPLOYEE','MK_SALES']) as (uid,e),employee_identity(a,roles=['EMPLOYEE','MK_MANAGER']) as (_,reviewer),employee_identity(a,roles=['EMPLOYEE','MK_SALES']) as (_,other):main(uid,e,reviewer,other)
 finally:
  fx.cleanup()
  if crm:tx('UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ('+values(crm)+') AND NOT archived;'+event(dict(id=fx.id),'personal-marketing-crm-fixtures',crm))
  (OUT/'personal-marketing-checks.json').write_text(json.dumps(dict(checks=checks,archivedCrm=len(crm),fixture=fx.id),ensure_ascii=False,indent=2),'utf-8')
