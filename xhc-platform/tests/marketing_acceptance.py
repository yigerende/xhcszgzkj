"""Real marketing + R&D + CRM approval checks. Finally retires every exact fixture ID."""
import json,uuid,secrets,sys
from decimal import Decimal
from pathlib import Path
import supply_operations_acceptance as h
from smoke import ROOT,call,client,login,check,checks
from cleanup_test_data import tx,lit,values,rows,event
from audit import sql
OUT=ROOT/'docs/verification/marketing';OUT.mkdir(parents=True,exist_ok=True)
h.tag='营销闭环验收-'+uuid.uuid4().hex[:8]
crm_ids=[];file_ids=[];registry=ROOT/'.local'/('marketing-fixtures-'+h.fixture.id+'.json')
def persist():registry.write_text(json.dumps(dict(crm=crm_ids,files=file_ids,users=h.users),ensure_ascii=False,indent=2),'utf-8')
def req(method,path,data=None,role='ADMIN',status=200):return h.req(method,path,data,h.a if role=='ADMIN' else h.sessions[role][1],status)
def user(role,alias=None):
 username='mkt_'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(20)
 req('POST','/admin/users',dict(username=username,displayName=h.tag+' '+(alias or role),orgId='example',securityLevel=100 if role in ['MK_MANAGER','RD_MANAGER'] else 30,roles=['EMPLOYEE',role],positions=[],password=password));h.users.append(username);persist()
 s=client();csrf=call(s,'GET','/api/auth/csrf').json();r=call(s,'POST','/api/auth/login',data=dict(username=username,password=password),headers={csrf['headerName']:csrf['token']});assert r.status_code==200;csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];h.sessions[alias or role]=(username,s)
def person(role):return h.person(role)
def ref(r):return {'id':r['id'],'label':r.get('name') or r.get('data',{}).get('title',h.tag)}
def crm(kind,data,role='MK_SALES',customer=None):
 r=req('POST','/crm/records/'+kind,dict(requestId=str(uuid.uuid4()),name=h.tag+' '+kind+' '+uuid.uuid4().hex[:5],securityLevel=0,customerId=customer['id'] if customer else None,data=data),role);crm_ids.append(r['id']);persist();return r
def readcrm(r,role='MK_SALES'):return req('GET','/crm/records/'+r['kind']+'/'+r['id'],role=role)
def command(r,action,extra=None,role='MK_SALES',status=200):
 r=readcrm(r,role);return req('POST','/crm/records/'+r['kind']+'/'+r['id']+'/'+action,dict(requestId=str(uuid.uuid4()),version=r['version'],**(extra or {})),role,status)
def create(mid,data,role='MK_SALES',status=200):return h.create(mid,data,role,status)
def edit(mid,r,data,role):
 r=h.read(mid,r,h.sessions[role][1]);return req('PUT',f'/models/{mid}/records/{r["id"]}',dict(version=r['version'],data={**r['data'],**data}),role)
def action(mid,r,suffix,role,status=200):
 r=h.read(mid,r,h.sessions[role][1]);actions=req('GET',f'/models/{mid}/records/{r["id"]}/actions',role=role);a=next(x for x in actions if x['id'].startswith(mid+'_'+suffix));req('POST',f'/models/{mid}/records/{r["id"]}/actions/{a["id"]}',dict(recordVersion=r['version'],actionVersion=a['version'],requestId=str(uuid.uuid4())),role,status);return h.read(mid,r,h.sessions[role][1])
def approve(mid,r,role='MK_SALES',reviewer='MK_MANAGER'):return h.approve(mid,r,role,reviewer)
def upload(role):
 s=h.sessions[role][1];r=call(s,'POST','/api/files',files={'file':(h.tag+'.txt',b'Isolated acceptance evidence; no business content.','text/plain')});assert r.status_code==200,r.text;f=r.json();file_ids.append(f['id']);persist();return f

def crm_approve(r):
 submitted=command(r,'submit',{'reason':'完整交易快照验收'});run_id=submitted['approvals'][0]['run_id'];h.fixture.register('runs',run_id)
 d=req('GET','/flows/runs/'+run_id,role='MK_MANAGER');h.fixture.register('records',sql('SELECT record_id FROM workflow_run WHERE id='+lit(run_id)))
 for file in d['data'].get('files') or []:check('Pending approver downloads frozen attachment',call(h.sessions['MK_MANAGER'][1],'GET','/api/files/'+file['id']+'?run='+run_id).status_code==200)
 if d['data'].get('items'):
  denied=call(h.sessions['MK_MANAGER'][1],'POST','/api/flows/runs/'+run_id+'/decision',json=dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='测试只读快照',patch={'amount':0}));check('Read-only commercial snapshot rejects approval tampering',denied.status_code==403)
 req('POST','/flows/runs/'+run_id+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision='APPROVE',comment='交易审核通过',patch={}), 'MK_MANAGER');return readcrm(r),d

def main():
 h.a=login('admin');check('Isolated development database',sql('SELECT current_database()')=='xhc_enterprise')
 for role in ['MK_SALES','MK_MANAGER','MK_ENGINEER','MK_QUALITY','MK_LOGISTICS','RD_MANAGER']:user(role)
 user('MK_SALES','OTHER_SALES');user('MK_MANAGER','MK_MANAGER_REVIEWER')
 customer=crm('customers',{'level':'B 重点客户'});other=crm('customers',{'level':'C 普通客户'},'OTHER_SALES')
 # Ordinary collaboration grants on this exact customer allow operational participants to select it.
 req('POST','/crm/customers/'+customer['id']+'/ownership',dict(requestId=str(uuid.uuid4()),version=customer['version'],owner=h.sessions['MK_SALES'][0],poolId=None,securityLevel=0,members=[dict(username=u,canEdit=False) for role,(u,s) in h.sessions.items() if role not in ['MK_SALES','OTHER_SALES']]))
 customer=readcrm(customer)
 contact=crm('contacts',{'position':'技术负责人'},customer=customer)
 opp=crm('opportunities',dict(amount='10000.00',currency='CNY',expected_date='2026-11-15',probability=60,need='20W PD 电源，安规与温升验收'),customer=customer)
 product=crm('products',dict(sku=h.tag,unit='片',price='10.00',currency='CNY',tax_rate=13),'ADMIN')
 base=req('GET','/model-references/initial?model=mk_demand&view=main&field=opportunity&id='+opp['id'],role='MK_SALES')['data'];check('CRM entry maps current customer, owner and demand',base['customer']['id']==customer['id'] and base['requirements']==opp['data']['need'])
 attachment=upload('MK_SALES')
 demand_data={**base,'contact':ref(contact),'manager':person('RD_MANAGER'),'priority':'正常项目','plan_end':'2026-11-30','attachments':[attachment]}
 create('mk_demand',{**demand_data,'customer':ref(other)},'MK_MANAGER',400)
 demand=create('mk_demand',demand_data);check('Other salesperson cannot read demand',call(h.sessions['OTHER_SALES'][1],'GET','/api/models/mk_demand/records/'+demand['id']).status_code==404)
 sample_data=dict(demand=ref(demand),customer=ref(customer),product=ref(product),owner=person('MK_SALES'),manager=person('MK_ENGINEER'),quantity=10,plan_end='2026-11-30',requirements='PD20W 样品验证')
 create('mk_sample',sample_data,'MK_SALES',409);demand=approve('mk_demand',demand)
 # Existing generic R&D request creates exactly the selected project tasks.
 initial=req('GET','/model-references/initial?model=rd_request&view=main&field=demand&id='+demand['id'],role='MK_SALES')['data']
 request=create('rd_request',{**initial,'selected_tasks':[dict(name='PD20W 方案验证',task_type='原理图',assignee=person('MK_ENGINEER'),reviewer=person('RD_MANAGER'),plan_end='2026-11-20',estimated_hours=8,acceptance='温升满足验收要求')], 'manager':person('RD_MANAGER')})
 request=approve('rd_request',request,reviewer='RD_MANAGER')
 projects=rows("SELECT id FROM model_record WHERE model_id='rd_project' AND data->'request'->>'id'="+lit(request['id']));assert len(projects)==1
 for r in projects:h.fixture.register('records',r['id'])
 tasks=rows("SELECT id FROM model_record WHERE model_id='rd_task' AND data->'project'->>'id'="+lit(projects[0]['id']))
 for r in tasks:h.fixture.register('records',r['id'])
 check('Demand approval leads to selected R&D project and tasks',len(tasks)==1)
 sample=create('mk_sample',sample_data);sample=approve('mk_sample',sample)
 task=create('mk_sample_task',dict(sample=ref(sample),customer=ref(customer),product=ref(product),owner=person('MK_SALES'),assignee=person('MK_ENGINEER'),quantity=10,plan_end='2026-11-05',requirements='制样验证'),'MK_MANAGER')
 create('mk_sample_task',{**task['data'],'title':h.tag+' extra','quantity':1},'MK_MANAGER',409)
 task=action('mk_sample_task',task,'start','MK_ENGINEER');task=edit('mk_sample_task',task,dict(completion='电气与外观完成',hours=8,attachments=[upload('MK_ENGINEER')]),'MK_ENGINEER');task=action('mk_sample_task',task,'finish','MK_ENGINEER')
 inspection=create('mk_sample_check',dict(task=ref(task),sample=ref(sample),owner=person('MK_QUALITY'),sales_owner=person('MK_SALES'),quantity=10,accepted=8,rejected=2,checked_on='2026-10-29',result_note='8 片合格',attachments=[upload('MK_QUALITY')]),'MK_QUALITY');inspection=action('mk_sample_check',inspection,'step','MK_QUALITY')
 shipment_data=dict(inspection=ref(inspection),sample=ref(sample),owner=person('MK_LOGISTICS'),sales_owner=person('MK_SALES'),quantity=8,recipient='测试技术人员',address='隔离测试地址',carrier='测试承运',tracking='TEST-TRACK',plan_end='2026-11-15',attachments=[upload('MK_LOGISTICS')])
 shipment=create('mk_shipping',shipment_data,'MK_LOGISTICS');create('mk_shipping',{**shipment_data,'quantity':1},'MK_LOGISTICS',409);shipment=action('mk_shipping',shipment,'send','MK_LOGISTICS')
 action('mk_sample',sample,'close','MK_SALES',400)
 feedback=create('mk_feedback',dict(shipment=ref(shipment),sample=ref(sample),owner=person('MK_SALES'),feedback_date='2026-10-29',result='需要改版',content='调整热设计后复验',attachments=[attachment]));feedback=action('mk_feedback',feedback,'step','MK_SALES')
 rework=create('mk_rework',dict(feedback=ref(feedback),sample=ref(sample),demand=ref(demand),customer=ref(customer),product=ref(product),owner=person('MK_SALES'),manager=person('MK_ENGINEER'),quantity=3,plan_end='2026-11-30',requirements='改版复验',attachments=[attachment]));rework=approve('mk_rework',rework)
 new_round=rows("SELECT id FROM model_record WHERE model_id='mk_sample' AND data->'previous_feedback'->>'id'="+lit(feedback['id']))
 for r in new_round:h.fixture.register('records',r['id'])
 check('Rework approval creates a fresh request with preserved attachments',len(new_round)==1 and req('GET','/models/mk_sample/records/'+new_round[0]['id'])['data']['attachments'][0]['id']==attachment['id'])
 # Finish the new round, using a new approval and delivery chain, then close only on customer acceptance.
 round2=req('GET','/models/mk_sample/records/'+new_round[0]['id']);round2=approve('mk_sample',round2,'MK_MANAGER','MK_MANAGER_REVIEWER')
 task2=create('mk_sample_task',dict(sample=ref(round2),customer=ref(customer),product=ref(product),owner=person('MK_SALES'),assignee=person('MK_ENGINEER'),quantity=3,plan_end='2026-11-05',requirements='改版制样'),'MK_MANAGER')
 task2=action('mk_sample_task',task2,'start','MK_ENGINEER');task2=edit('mk_sample_task',task2,dict(completion='改版完成',hours=2,attachments=[upload('MK_ENGINEER')]),'MK_ENGINEER');task2=action('mk_sample_task',task2,'finish','MK_ENGINEER')
 check2=create('mk_sample_check',dict(task=ref(task2),sample=ref(round2),owner=person('MK_QUALITY'),sales_owner=person('MK_SALES'),quantity=3,accepted=3,rejected=0,checked_on='2026-10-29',result_note='复验合格',attachments=[upload('MK_QUALITY')]),'MK_QUALITY');check2=action('mk_sample_check',check2,'step','MK_QUALITY')
 shipping2=create('mk_shipping',{**shipment_data,'inspection':ref(check2),'sample':ref(round2),'quantity':3},'MK_LOGISTICS');shipping2=action('mk_shipping',shipping2,'send','MK_LOGISTICS')
 final_feedback=create('mk_feedback',dict(shipment=ref(shipping2),sample=ref(round2),owner=person('MK_SALES'),feedback_date='2026-10-29',result='验收通过',content='客户已确认通过',attachments=[attachment]));final_feedback=action('mk_feedback',final_feedback,'step','MK_SALES')
 round2=action('mk_sample',round2,'close','MK_SALES');check('Resent sample closes only after confirmed customer acceptance',round2['data']['status']=='已关闭' and round2['data']['close_note']=='客户已确认通过')
 # Product/tax/discount/source-version/attachments are all frozen in the form and source evidence.
 quote=crm('quotes',dict(opportunity=opp['id'],currency='CNY',valid_until='2026-12-31',items=[dict(product=product['id'],quantity=3,price='10.00',discount=10,tax=13)],payment_terms='30 天',files=[attachment]),customer=customer)
 quote,run=crm_approve(quote);check('Full item snapshot and exact tax-discount total',Decimal(str(run['data']['amount']))==Decimal('30.51') and run['data']['items'][0]['product']==product['id'] and run['data']['items'][0]['tax']==13 and run['data']['files'][0]['id']==attachment['id'])
 decision=sql("SELECT id FROM workflow_decision WHERE run_id="+lit(run['id'])+" AND decision='APPROVE' ORDER BY id DESC LIMIT 1");r=call(h.sessions['MK_MANAGER'][1],'GET','/api/files/'+attachment['id']+'?decisionId='+decision);check('Handled approver downloads authorized historical attachment',r.status_code==200)
 check('Source fingerprint stored for submitted revision',sql('SELECT length(source_fingerprint) FROM crm_approval WHERE run_id='+lit(run['id']))=='64')
 order=crm('orders',dict(currency='CNY',expected_date='2026-11-15',items=[dict(product=product['id'],quantity=3,price='10.00',discount=10,tax=13)]),customer=customer);order,order_run=crm_approve(order)
 plan=crm('receivables',dict(order=order['id'],amount='30.51',currency='CNY',due_date='2026-11-30'),customer=customer)
 payment=crm('payments',dict(receivable=plan['id'],amount='20.00',currency='CNY',paid_date='2026-10-29'),'ADMIN',customer=customer)
 target=create('mk_person_target',dict(owner=person('MK_SALES'),period='2026-Q4',currency='CNY',order_target=100,receipt_target=100),'MK_MANAGER')
 check('Quarter target separates orders, registered receipts and weighted opportunities',Decimal(str(target['data']['order_actual']))==Decimal('30.51') and Decimal(str(target['data']['receipt_actual']))==20 and Decimal(str(target['data']['forecast']))==6000)
 duplicate={**target['data'],'title':h.tag+' duplicate'};create('mk_person_target',duplicate,'MK_MANAGER',409)
 check('Salesperson can read own target',req('GET','/models/mk_person_target/records/'+target['id'],role='MK_SALES')['id']==target['id'])
 check('Other salesperson cannot read target',call(h.sessions['OTHER_SALES'][1],'GET','/api/models/mk_person_target/records/'+target['id']).status_code==404)
 target_usd=create('mk_person_target',dict(owner=person('MK_SALES'),period='2026-Q4',currency='USD',order_target=100,receipt_target=100),'MK_MANAGER');check('Separate currency does not aggregate CNY',target_usd['data']['order_actual']==0 and target_usd['data']['forecast']==0)
 for size in [10,50,100,1000]:check('Real marketing pagination '+str(size),req('GET','/models/mk_sample/workspaces/main/records?pageSize='+str(size),role='MK_SALES')['pageSize']==size)
 # Revoke the real user's role without relogin. Existing sessions lose menu/model/entry access.
 u=h.sessions['MK_SALES'][0];version=int(sql('SELECT access_version FROM app_user WHERE username='+lit(u)))
 req('PUT','/admin/access/users/'+u,dict(orgId='example',securityLevel=30,version=version,roles=['EMPLOYEE'],positions=[]))
 check('Live role revocation removes model data on existing session',call(h.sessions['MK_SALES'][1],'GET','/api/models/mk_demand/records/'+demand['id']).status_code==403)
 entries=req('GET','/model-references/entries?source=CRM&target=opportunities&id='+opp['id'],role='MK_SALES')['items'];check('Source entry disappears when its model/menu grant is revoked',not any(x['model']=='mk_demand' for x in entries))
 check('Audited demand changes',int(sql('SELECT count(*) FROM audit_event WHERE resource_id='+lit(demand['id'])+" AND stage='BUSINESS'"))>0)
 print('Marketing checks:',len(checks))

def cleanup():
 h.fixture.cleanup()
 if crm_ids:
  saved=rows('SELECT id,kind,version,archived FROM crm_record WHERE id IN ('+values(crm_ids)+')');(OUT/('crm-cleanup-'+h.fixture.id+'.json')).write_text(json.dumps(saved,ensure_ascii=False,indent=2),'utf-8')
  # Reviewed exact IDs; retain approval relations, snapshots and immutable audit.
  tx('UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ('+values(crm_ids)+') AND NOT archived;'+event({'id':h.fixture.id},'crm-record',crm_ids))

  assert sql('SELECT count(*) FROM crm_record WHERE id IN ('+values(crm_ids)+') AND NOT archived')=='0'
 for username in h.users:
  r=next(x for x in req('GET','/admin/users') if x['username']==username)
  if r['enabled']:req('PUT','/admin/users/'+username+'/state',dict(version=r['version'],enabled=False))
 persist()
if __name__=='__main__':
 try:main()
 finally:
  try:cleanup()
  finally:(OUT/'acceptance.json').write_text(json.dumps(dict(fixtureId=h.fixture.id,checks=checks),ensure_ascii=False,indent=2),'utf-8')
