"""Role-based acceptance of installed, generic procurement configuration.
External master records are explicit synthetic LOCAL fixtures, never imported Kingdee data.
All operational documents and approvals use real APIs. Exact fixtures are retired in finally.
"""
import json,uuid,secrets,sys,time
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from fixture_cleanup import FixtureCleanup
sys.path.insert(0,str(ROOT/'scripts'))
from cleanup_test_data import tx,lit,rows
from audit import sql

OUT=ROOT/'docs/verification/supply-operations';OUT.mkdir(parents=True,exist_ok=True)
fixture=FixtureCleanup();a=None;users=[];tag='采购闭环验收-'+uuid.uuid4().hex[:8];versions={};sessions={}
def req(method,path,body=None,s=None,status=200):
 r=call(s or a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:raise AssertionError(f'{method} {path}: {r.status_code} {r.text[:600]} expected {status}')
 return r.json() if r.content else {}
def user(role):
 username='sct_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(20)
 req('POST','/admin/users',dict(username=username,displayName=tag+' '+role,orgId='example',securityLevel=30,roles=['EMPLOYEE']+([] if role=='EMPLOYEE' else [role]),positions=[],password=password));users.append(username)
 s=client();csrf=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=username,password=password),headers={csrf['headerName']:csrf['token']});assert r.status_code==200;csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];sessions[role]=(username,s);return username,s
def person(role):return {'id':sessions[role][0],'label':sessions[role][0]}
def ref(r):return {'id':r['id'],'label':r.get('data',{}).get('title',tag)}
def read(mid,r,s=None):return req('GET',f'/models/{mid}/records/{r["id"]}',s=s)
def create(mid,data,role='ADMIN',status=200,key=None):
 s=a if role=='ADMIN' else sessions[role][1]
 if mid not in versions:versions[mid]=req('GET','/models/'+mid,s=s)['version']
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=versions[mid],requestId=key or str(uuid.uuid4()),data={'title':tag,**data}),s,status)
 if status==200:fixture.register('records',r['id'])
 return r
def step(mid,r,role):
 s=sessions[role][1];r=read(mid,r,s);actions=req('GET',f'/models/{mid}/records/{r["id"]}/actions',s=s);action=next(x for x in actions if x['id'].startswith(mid+'_step'))
 req('POST',f'/models/{mid}/records/{r["id"]}/actions/{action["id"]}',dict(actionVersion=action['version'],recordVersion=r['version'],requestId=str(uuid.uuid4())),s)
 return read(mid,r,s)
def approve(mid,r,applicant,reviewer='SC_MANAGER'):
 s=sessions[applicant][1];r=read(mid,r,s);flows=req('GET',f'/flows/catalog?modelId={mid}&modelVersion={r["schema_version"]}',s=s);assert flows
 f=flows[0];run=req('POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=f['version'],workflowRevision=f['revision'],recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())),s);fixture.register('runs',run['id'])
 manager=sessions[reviewer][1];d=req('GET','/flows/runs/'+run['id'],s=manager)
 req('POST','/flows/runs/'+run['id']+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='隔离业务验收',patch={}),manager)
 return read(mid,r,s)
def seed(mid,data):
 rid=str(uuid.uuid4());fixture.register('records',rid);data={'title':tag+' · 非金蝶主数据夹具',**data};version=req('GET','/models/'+mid)['version'];request=str(uuid.uuid4());payload=json.dumps(data,ensure_ascii=False)
 audit=json.dumps(dict(fixtureId=fixture.id,recordId=rid,modelId=mid,synthetic=True,externalConnection=False),ensure_ascii=False)
 tx(f"INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) VALUES ({lit(rid)}::uuid,{lit(mid)},{version},'admin','example',{lit(payload)}::jsonb,{lit(request)}::uuid);\n"+f"INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,request_id,details) VALUES('system:fixture-seed','maintenance:fixture-seed',{lit(rid)},'config','隔离验收','登记非金蝶主数据测试夹具','model-record','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system',{lit(fixture.id)}::uuid,{lit(audit)}::jsonb);")
 return req('GET',f'/models/{mid}/records/{rid}')
def main():
 global a
 a=login('admin');assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 for role in ['EMPLOYEE','SC_BUYER','SC_STOREKEEPER','SC_QUALITY','SC_MANAGER','SC_FINANCE']:user(role)
 create('sc_material',dict(title=tag,code='NO_IMPORT'),status=403);check('Formal external master creation stays disconnected',True)
 material=seed('sc_material',dict(code='TEST-'+fixture.id[:8],unit='个'));supplier=seed('sc_supplier',dict(code='TEST-S-'+fixture.id[:8]));warehouse=seed('sc_warehouse',dict(code='TEST-W-'+fixture.id[:8]));warehouse2=seed('sc_warehouse',dict(code='TEST-X-'+fixture.id[:8]));location=seed('sc_location',dict(code='TEST-L-'+fixture.id[:8],warehouse=ref(warehouse)))
 employee=sessions['EMPLOYEE'][1];check('Employee can select shared material and warehouse',req('GET','/model-references?source=MODEL&target=sc_material&q='+tag,s=employee)['total']>=1)
 line=dict(material=ref(material),quantity=10,unit='个')
 purchase=create('sc_request',dict(owner=person('EMPLOYEE'),purchase_type='研发样品',required_date='2026-11-15',currency='CNY',items=[line]),'EMPLOYEE')
 create('sc_order',dict(request=ref(purchase),supplier=ref(supplier),owner=person('SC_BUYER'),expected_date='2026-11-15',currency='CNY',items=[{**line,'unit_price':3.25,'tax':13}]),'SC_BUYER',409)
 purchase=approve('sc_request',purchase,'EMPLOYEE');check('Employee purchase request requires real approval',purchase['approval_status']=='APPROVED')
 buyer=sessions['SC_BUYER'][1];initial=req('GET',f'/model-references/initial?model=sc_order&view=main&field=request&id={purchase["id"]}',s=buyer)['data'];check('Order entry carries approved request details',initial['items'][0]['material']['id']==material['id'])
 order=create('sc_order',dict(request=ref(purchase),supplier=ref(supplier),owner=person('SC_BUYER'),expected_date='2026-11-15',currency='CNY',items=[{**line,'unit_price':3.25,'tax':13}]),'SC_BUYER');order=approve('sc_order',order,'SC_BUYER')
 create('sc_order',dict(request=ref(purchase),supplier=ref(supplier),owner=person('SC_BUYER'),expected_date='2026-11-15',currency='CNY',items=[{**line,'quantity':1}]),'SC_BUYER',409)
 for role in ['SC_STOREKEEPER','SC_QUALITY']:check(role+' cannot read commercial item prices','items' not in read('sc_order',order,sessions[role][1])['data'])
 check('Finance can read authorized commercial details',read('sc_order',order,sessions['SC_FINANCE'][1])['data']['items'][0]['unit_price']==3.25)
 create('sc_order',dict(request=ref(purchase)),'SC_STOREKEEPER',403)
 arrival=create('sc_arrival',dict(order=ref(order),supplier=ref(supplier),warehouse=ref(warehouse),material=ref(material),batch='B1',received=6,arrival_date='2026-10-29',owner=person('SC_STOREKEEPER')),'SC_STOREKEEPER')
 second=create('sc_arrival',dict(order=ref(order),supplier=ref(supplier),warehouse=ref(warehouse),material=ref(material),batch='B2',received=4,arrival_date='2026-10-29',owner=person('SC_STOREKEEPER')),'SC_STOREKEEPER')
 create('sc_arrival',dict(order=ref(order),supplier=ref(supplier),warehouse=ref(warehouse),material=ref(material),received=1,arrival_date='2026-10-29',owner=person('SC_STOREKEEPER')),'SC_STOREKEEPER',409)
 inspection_data=dict(arrival=ref(arrival),material=ref(material),batch='B1',owner=person('SC_QUALITY'),inspection_date='2026-10-29',received=6,accepted=5,rejected=1,result='合格')
 create('sc_inspection',inspection_data,'SC_QUALITY',409);arrival=step('sc_arrival',arrival,'SC_STOREKEEPER');inspection=create('sc_inspection',inspection_data,'SC_QUALITY')
 receipt_data=dict(inspection=ref(inspection),material=ref(material),warehouse=ref(warehouse),location=ref(location),batch='B1',quantity=3,operation_date='2026-10-29',owner=person('SC_STOREKEEPER'))
 create('sc_receipt',receipt_data,'SC_STOREKEEPER',409);inspection=approve('sc_inspection',inspection,'SC_QUALITY');receipt=create('sc_receipt',receipt_data,'SC_STOREKEEPER');create('sc_receipt',{**receipt_data,'quantity':2},'SC_STOREKEEPER');create('sc_receipt',{**receipt_data,'quantity':1},'SC_STOREKEEPER',409)
 create('sc_receipt',{**receipt_data,'warehouse':ref(warehouse2),'quantity':1},'SC_STOREKEEPER',400)
 receipt=step('sc_receipt',receipt,'SC_STOREKEEPER');receipt=step('sc_receipt',receipt,'SC_STOREKEEPER');check('Receipt ends awaiting Kingdee confirmation, without fake posting',receipt['data']['status']=='待金蝶确认' and not receipt['data'].get('kingdee_no'))
 issue_request=create('sc_issue_request',dict(owner=person('EMPLOYEE'),warehouse=ref(warehouse),purpose='研发试验',required_date='2026-11-01',items=[{**line,'quantity':8}]),'EMPLOYEE');issue_request=approve('sc_issue_request',issue_request,'EMPLOYEE')
 issue_data=dict(request=ref(issue_request),material=ref(material),warehouse=ref(warehouse),location=ref(location),batch='B1',quantity=5,operation_date='2026-10-29',owner=person('SC_STOREKEEPER'),recipient=person('EMPLOYEE'))
 issue=create('sc_issue',issue_data,'SC_STOREKEEPER');create('sc_issue',{**issue_data,'quantity':3},'SC_STOREKEEPER');create('sc_issue',{**issue_data,'quantity':1},'SC_STOREKEEPER',409)
 returned=dict(source=ref(issue),material=ref(material),warehouse=ref(warehouse),batch='B1',quantity=2,quality='合格',owner=person('SC_STOREKEEPER'))
 create('sc_return',returned,'SC_STOREKEEPER',409);issue=step('sc_issue',issue,'SC_STOREKEEPER');issue=step('sc_issue',issue,'SC_STOREKEEPER');ret=create('sc_return',returned,'SC_STOREKEEPER');ret=approve('sc_return',ret,'SC_STOREKEEPER');create('sc_return',{**returned,'quantity':4},'SC_STOREKEEPER',409);check('Partial issue and return follow upstream quantities',True)
 transfer=create('sc_transfer',dict(material=ref(material),from_warehouse=ref(warehouse),to_warehouse=ref(warehouse2),quantity=4,owner=person('SC_STOREKEEPER'),plan_date='2026-11-01'),'SC_STOREKEEPER');transfer=approve('sc_transfer',transfer,'SC_STOREKEEPER')
 job=create('sc_transfer_task',dict(transfer=ref(transfer),material=ref(material),owner=person('SC_STOREKEEPER'),sent=4,received=4),'SC_STOREKEEPER');create('sc_transfer_task',dict(transfer=ref(transfer),material=ref(material),owner=person('SC_STOREKEEPER'),sent=1),'SC_STOREKEEPER',409)
 for _ in range(3):job=step('sc_transfer_task',job,'SC_STOREKEEPER')
 count=create('sc_count',dict(warehouse=ref(warehouse),owner=person('SC_STOREKEEPER'),count_date='2026-10-29',scope='专项盘点',items=[dict(material=ref(material),batch='B1',book_qty=5,counted_qty=4)]),'SC_STOREKEEPER')
 adjust_data=dict(count=ref(count),warehouse=ref(warehouse),material=ref(material),batch='B1',book_qty=5,actual_qty=4,owner=person('SC_STOREKEEPER'))
 create('sc_adjustment',adjust_data,'SC_STOREKEEPER',409)
 for _ in range(3):count=step('sc_count',count,'SC_STOREKEEPER')
 adjustment=create('sc_adjustment',adjust_data,'SC_STOREKEEPER');adjustment=approve('sc_adjustment',adjustment,'SC_STOREKEEPER','SC_FINANCE');check('Count differences reach finance approval',adjustment['approval_status']=='APPROVED')
 disposal=create('sc_disposal',dict(material=ref(material),warehouse=ref(warehouse),batch='B1',quantity=2,reason='设计变更',method='项目复用',estimated_recovery=5,currency='CNY',owner=person('SC_MANAGER')),'SC_MANAGER');disposal=approve('sc_disposal',disposal,'SC_MANAGER','SC_FINANCE')
 work=dict(disposal=ref(disposal),material=ref(material),owner=person('SC_STOREKEEPER'),quantity=2,currency='CNY')
 execution=create('sc_disposal_task',work,'SC_STOREKEEPER');create('sc_disposal_task',{**work,'quantity':1},'SC_STOREKEEPER',409)
 for _ in range(3):execution=step('sc_disposal_task',execution,'SC_STOREKEEPER')
 check('Approved disposal is bounded and stays awaiting ERP confirmation',execution['data']['status']=='待金蝶确认')
 for mid,r,field in [('sc_receipt',receipt,'quantity'),('sc_issue',issue,'quantity'),('sc_transfer_task',job,'received'),('sc_disposal_task',execution,'quantity')]:
  current=read(mid,r,sessions['SC_STOREKEEPER'][1]);req('PUT',f'/models/{mid}/records/{r["id"]}',dict(version=current['version'],data={**current['data'],field:0.5}),sessions['SC_STOREKEEPER'][1],409);check(mid+' confirmed execution cannot change used quantity',True)
 for mid in ['sc_stock','sc_aging']:
  req('POST','/admin/models/'+mid+'/alerts/'+('safety' if mid=='sc_stock' else 'stagnant')+'/check');states=req('GET','/admin/models/'+mid+'/alerts/status')['items'];check(mid+' distinguishes disconnected source from zero risk',all(x['status']=='WAITING_SOURCE' for x in states))
 for size in [10,50,100,1000]:check('Actual supply workspace backend pagination '+str(size),req('GET','/models/sc_receipt/workspaces/main/records?pageSize='+str(size),s=sessions['SC_STOREKEEPER'][1])['pageSize']==size)
 check('Ordinary employee cannot inspect procurement order ledger',call(employee,'GET','/api/models/sc_order/records').status_code==403)
 check('Formal application remains entirely configured',len(json.loads((ROOT/'configurations/supply-chain/manifest.json').read_text('utf-8'))['models'])==32)
 print('Supply role checks:',len(checks))
if __name__=='__main__':
 try:main()
 finally:
  try:
   fixture.cleanup()
   for username in users:
    row=next(x for x in req('GET','/admin/users') if x['username']==username)
    if row['enabled']:req('PUT','/admin/users/'+username+'/state',dict(version=row['version'],enabled=False))
  finally:(OUT/'role-results.json').write_text(json.dumps(dict(fixtureId=fixture.id,checks=checks),ensure_ascii=False,indent=2),'utf-8')
