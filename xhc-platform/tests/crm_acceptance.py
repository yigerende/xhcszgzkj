"""CRM real HTTP/PG acceptance. Retains clearly labelled, audited test fixtures."""
import json,uuid,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from category_fixtures import category_id
from smoke import ROOT,call,login,check,checks,client
from audit import sql,literal
from access_fixtures import revoked_role_permission
S=uuid.uuid4().hex[:8];prefix='CRM-TEST-'+S
admin=employee=None;records={}
def req(s,m,p,body=None):return call(s,m,p,**({'json':body} if body is not None else {}))
def ok(label,r,code=200):
 if r.status_code!=code:print('HTTP',r.status_code,r.text[:350])
 check(label,r.status_code==code);return r.json() if r.content else {}
def create(k,data=None,customer=None,who=None,name=None):
 b={'requestId':str(uuid.uuid4()),'name':name or prefix+' '+k,'data':data or {},'customerId':customer,'securityLevel':0}
 r=ok('Create '+k,req(who or admin,'POST','/api/crm/records/'+k,b));records.setdefault(k,[]).append(r);return r,b
def edit(r,data,who=None):return req(who or admin,'PUT','/api/crm/records/'+r['kind']+'/'+r['id'],{'version':r['version'],'name':r['name'],'data':data,'customerId':r['customer_id'],'securityLevel':r['security_level']})
def cmd(r,a,extra=None,who=None):return req(who or admin,'POST','/api/crm/'+('customers/'+r['id'] if a in ['claim','ownership'] else 'records/'+r['kind']+'/'+r['id'])+'/'+a,{'requestId':str(uuid.uuid4()),'version':r['version'],**(extra or {})})
def detail(r,who=None):return ok('Reload '+r['kind'],req(who or admin,'GET','/api/crm/records/'+r['kind']+'/'+r['id']))
def main():
 global admin,employee
 check('Isolated development PG',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
 admin=login('admin');employee=login('employee')
 ok('Anonymous CRM denied',req(client(),'GET','/api/crm/catalog'),401)
 ok('Employee admin CRM denied',req(employee,'GET','/api/admin/crm/configs'),403)
 cat=ok('CRM catalogue',req(admin,'GET','/api/crm/catalog'));check('17 registered real objects',len(cat)==17)
 c,b=create('customers',{'level':'B 重点客户','contact':'验收联系人','phone':'13800000000','notes':'CRM 测试用数据'},who=employee)
 replay=ok('Create retry idempotent',req(employee,'POST','/api/crm/records/customers',b));check('Same record on retry',c['id']==replay['id'])
 ok('Different retry rejected',req(employee,'POST','/api/crm/records/customers',{**b,'name':b['name']+' different'}),409)
 ok('Duplicate customer rejected',req(admin,'POST','/api/crm/records/customers',{**b,'requestId':str(uuid.uuid4())}),409)
 ok('Null fields rejected',req(admin,'POST','/api/crm/records/customers',{'requestId':str(uuid.uuid4()),'name':prefix,'securityLevel':0,'data':None}),400)
 hidden,_=create('customers',{'level':'C 普通客户'},name=prefix+' isolated')
 ok('Other owner details denied',req(employee,'GET','/api/crm/records/customers/'+hidden['id']),404)
 r=ok('Update versioned customer',edit(c,{**c['data'],'region':'深圳'},employee));ok('Stale update denied',edit(c,c['data'],employee),409);c=r
 ok('Parent cycle blocked',edit(c,{**c['data'],'parent_customer':c['id']},employee),400)
 pool=ok('Configure customer pool',req(admin,'POST','/api/admin/crm/pools',{'name':prefix+' 公海','version':0,'claimMode':'SELF','protectDays':7,'recycleDays':30,'capacity':10000,'enabled':True}))
 ok('Move customer to pool',cmd(c,'ownership',{'owner':None,'poolId':pool['id'],'members':[],'securityLevel':0}));c=detail(c)
 pool_view=ok('Pool customer public view',req(employee,'GET','/api/crm/records/customers/'+c['id']));check('Pool contact and notes redacted',pool_view['poolRestricted'] and 'phone' not in pool_view['data'] and 'notes' not in pool_view['data'])
 with ThreadPoolExecutor(2) as x:results=list(x.map(lambda s:cmd(c,'claim',who=s),[admin,employee]))
 check('Competing claims exactly one succeeds',sorted(r.status_code for r in results)==[200,409]);c=detail(c)
 ok('Assign to employee',cmd(c,'ownership',{'owner':'employee','poolId':None,'members':[],'securityLevel':0}));c=detail(c)
 contact,_=create('contacts',{'position':'采购','phone':'13800000001'},c['id'],employee)
 opp,_=create('opportunities',{'amount':'1000.00','currency':'CNY','expected_date':'2027-01-01','need':'验收需求'},c['id'],employee)
 product,_=create('products',{'sku':prefix,'unit':'片','price':'10.00','currency':'CNY','tax_rate':13})
 quote,_=create('quotes',{'currency':'CNY','valid_until':'2027-01-01','items':[{'product':product['id'],'quantity':3,'price':'10.00','discount':10,'tax':13}]},c['id'],employee)
 check('Exact tax/discount calculation',float(quote['data']['amount'])==30.51)
 ok('Approval status spoof denied',cmd(quote,'transition',{'status':'已通过'},employee),409)
 ok('Trade cannot bypass approval',cmd(quote,'transition',{'status':'已确认'},employee),409)
 recv,_=create('receivables',{'amount':'100.00','currency':'CNY','due_date':'2026-10-23'},c['id'])
 payment,_=create('payments',{'receivable':recv['id'],'amount':'60.00','currency':'CNY','paid_date':'2026-10-23'},c['id'])
 recv=detail(recv);check('Payment accumulated',float(recv['data']['received'])==60 and recv['status']=='部分回款')
 ok('Cannot reduce plan below received',edit(recv,{**recv['data'],'amount':30}),409)
 ok('Overpayment blocked',req(admin,'POST','/api/crm/records/payments',{'requestId':str(uuid.uuid4()),'name':prefix+' overflow','securityLevel':0,'customerId':c['id'],'data':{'receivable':recv['id'],'amount':50,'currency':'CNY','paid_date':'2026-10-23'}}),409)
 payment=ok('Reverse registered payment',cmd(payment,'transition',{'status':'已作废','reason':'验收冲销'}));check('Reversal aggregate restored',float(detail(recv)['data']['received'])==0)
 ok('Double reversal blocked',cmd(payment,'transition',{'status':'已作废','reason':'重复冲销'}),400)
 service,_=create('service',{'type':'技术支持','priority':'高','issue':'验收服务事项'},c['id'],employee);check('SLA deadline generated',bool(service['data']['due_date']))
 ok('Service resolution required',cmd(service,'transition',{'status':'已解决'},employee),400)
 for k,data in [('activities',{'method':'电话','due_date':'2026-10-23','result':'验收跟进'}),('samples',{'product':product['id'],'quantity':1}),('contracts',{'amount':100,'currency':'CNY'}),('orders',{'items':[{'product':product['id'],'quantity':1,'price':10}],'currency':'CNY'}),('invoices',{'amount':100,'currency':'CNY','title':'验收发票'}),('leads',{'company':prefix+' new lead'}),('campaigns',{'channel':'验收'}),('partners',{'type':'经销商'})]:create(k,data,c['id'] if k not in ['leads','campaigns','partners'] else None,employee)
 create('registrations',{'partner':records['partners'][0]['id'],'protect_until':'2027-01-01','requirement':'验收报备'},c['id'],employee)
 for k in ['customers','contacts','leads','opportunities','activities','products','quotes','samples','contracts','orders','receivables','payments','invoices','service','campaigns','partners','registrations']:
  page=ok('Real page '+k,req(admin,'GET','/api/crm/records/'+k+'?page=1&pageSize=10'));check('Paging '+k,'total' in page and page['pageSize']==10 and len(page['items'])<=10)
 ok('Invalid page size rejected',req(admin,'GET','/api/crm/records/customers?pageSize=25'),400)
 with revoked_role_permission(sql,'EMPLOYEE','crm:financial:read'):
  limited=ok('Finance field revocation live',req(employee,'GET','/api/crm/records/opportunities/'+opp['id']));check('Amount redacted', 'amount' not in limited['data'])
 try:
  sql("CREATE FUNCTION crm_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='crm:create' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated CRM audit test'; END IF; RETURN NEW; END $$; CREATE TRIGGER crm_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION crm_test_audit_fail();")
  body={'requestId':str(uuid.uuid4()),'name':prefix+' rollback','securityLevel':0,'data':{'level':'B 重点客户'}}
  ok('Audit failure blocks write',req(employee,'POST','/api/crm/records/customers',body),503)
 finally:sql('DROP TRIGGER IF EXISTS crm_test_audit_fail ON audit_event; DROP FUNCTION IF EXISTS crm_test_audit_fail();')
 check('Business rollback',sql('SELECT count(*) FROM crm_record WHERE name='+literal(prefix+' rollback'))=='0')
 ok('Initialize approval model',req(admin,'POST','/api/admin/crm/approval-model'))
 fields=['title','kind','customer','amount','currency','summary'];fid='crmtest_'+S
 definition={'modelId':'crm_approval','modelVersion':1,'nodes':[{'id':'napprove','name':'CRM 审批验收','condition':None,'approver':{'type':'USER','id':'admin','includeDescendants':False},'fields':{f:'READ' for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
 flow=ok('Create CRM workflow',req(admin,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':prefix+' approval','definition':definition}))
 flow=ok('Publish CRM workflow',req(admin,'POST','/api/admin/flow-designs/'+fid+'/publish',{'version':flow['version']}))
 permission=ok('Get flow grant',req(admin,'GET','/api/admin/access/resources/flow:'+fid+':start'))['resource']
 ok('Grant test flow',req(admin,'PUT','/api/admin/access/resources/flow:'+fid+':start',{'name':permission['name'],'enabled':True,'minLevel':0,'version':permission['version'],'rules':[{'subjectType':'ROLE','subjectId':r,'minLevel':0,'maxLevel':100,'includeDescendants':False} for r in ['ADMIN','EMPLOYEE']]}))
 configs=ok('CRM configuration',req(admin,'GET','/api/admin/crm/configs'));trade=next(r for r in configs if r['key']=='trade');old_trade=json.loads(json.dumps(trade['data']))
 try:
  trade['data']['workflows']['quotes']=fid
  saved=ok('Bind real workflow',req(admin,'PUT','/api/admin/crm/configs/trade',{'version':trade['version'],'data':trade['data']}))
  quote=ok('Submit CRM to Flowable',cmd(quote,'submit',{'reason':'验收签字'},employee));check('Pending CRM and actual run',quote['status']=='待审批' and bool(quote['approvals'][0]['run_id']))
  ok('Pending edit locked',edit(quote,quote['data'],employee),409)
  run=ok('Approver opens real run',req(admin,'GET','/api/flows/runs/'+quote['approvals'][0]['run_id']))
  ok('Complete real approval',req(admin,'POST','/api/flows/runs/'+run['id']+'/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':'APPROVE','comment':'验收通过','patch':{}}))
  quote=detail(quote,employee);check('Approval result automatically committed',quote['status']=='已通过')
  quote=ok('Confirm approved quote',cmd(quote,'transition',{'status':'已确认'},employee))
  qv=ok('New quote version',req(employee,'POST','/api/crm/quotes/'+quote['id']+'/version',{'version':quote['version'],'requestId':str(uuid.uuid4())}));check('Version 2 new draft',qv['data']['revision']==2 and qv['status']=='草稿')
  ok('Same quote cannot branch duplicate revision',req(employee,'POST','/api/crm/quotes/'+quote['id']+'/version',{'version':quote['version'],'requestId':str(uuid.uuid4())}),409)
 finally:
  current=next(r for r in req(admin,'GET','/api/admin/crm/configs').json() if r['key']=='trade');ok('Restore CRM trade bindings',req(admin,'PUT','/api/admin/crm/configs/trade',{'version':current['version'],'data':old_trade}))
 automation=ok('Run bounded automation',req(admin,'POST','/api/admin/crm/automation/run'));check('Automation scanned real data',automation['scanned']>0)
 ok('Automation history paged',req(admin,'GET','/api/admin/crm/automation/runs?page=1&pageSize=10'))
 check('Committed customer audited',int(sql("SELECT count(*) FROM audit_event WHERE resource_id="+literal(c['id'])+" AND stage='BUSINESS' AND module='CRM'"))>0)
 out=ROOT/'docs/verification/crm';out.mkdir(parents=True,exist_ok=True);(out/'acceptance.json').write_text(json.dumps({'prefix':prefix,'checks':checks,'fixtures':{k:[r['id'] for r in v] for k,v in records.items()}},ensure_ascii=False,indent=2),encoding='utf-8');print('CRM acceptance checks:',len(checks))
if __name__=='__main__':main()
