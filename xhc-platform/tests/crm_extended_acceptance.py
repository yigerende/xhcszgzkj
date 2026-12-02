"""CRM source chain, immutable approvals, governance, file and retry integration checks.
Only the owned local PG instance; all fixtures retained, temporary policies/config restored.
"""
import json, uuid
from concurrent.futures import ThreadPoolExecutor
import crm_acceptance as t
from category_fixtures import category_id
from smoke import ROOT, call, login, check, checks
from audit import sql, literal
from access_fixtures import revoked_role_permission

def main():
    check('Isolated local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    t.admin=login('admin');t.employee=login('employee');a=t.admin;e=t.employee
    req,ok,create,detail,cmd=t.req,t.ok,t.create,t.detail,t.cmd
    prefix=t.prefix+' EXT'
    c,_=create('customers',{'level':'A 战略客户','contact':'验收','phone':'13800000008'},who=e,name=prefix+' customer')
    stats=ok('Scoped customer cards',req(e,'GET','/api/crm/records/customers/stats'))
    check('Stats counts and configured follow days',stats['total']>=1 and stats['important']>=1 and stats['followDays']>=1)
    filtered=ok('Customer level database filter',req(e,'GET','/api/crm/records/customers?level=A%20战略客户'))
    check('Filter applies before pagination',all(r['data']['level']=='A 战略客户' for r in filtered['items']))
    for size in [10,50,100,1000]:
        result=ok('Page size '+str(size),req(a,'GET',f'/api/crm/records/customers?pageSize={size}'))
        check('Real total '+str(size),result['pageSize']==size and len(result['items'])<=size)
    first=req(a,'GET','/api/crm/records/customers?pageSize=10&page=1').json();second=req(a,'GET','/api/crm/records/customers?pageSize=10&page=2').json()
    check('Second page differs',not set(r['id'] for r in first['items'])&set(r['id'] for r in second['items']))
    attachment=ok('Upload existing attachment API',call(e,'POST','/api/files',files={'file':(prefix+'.txt',b'crm-attachment-proof','text/plain')}))
    c=ok('Link real file to customer',t.edit(c,{**c['data'],'files':[attachment]},e))
    download=call(e,'GET',f"/api/crm/records/customers/{c['id']}/files/{attachment['id']}")
    check('CRM authorized file download',download.status_code==200 and download.content==b'crm-attachment-proof')
    hidden,_=create('customers',{},name=prefix+' hidden')
    ok('Other record cannot borrow file',req(e,'GET',f"/api/crm/records/customers/{hidden['id']}/files/{attachment['id']}"),404)
    menu=req(a,'GET','/api/admin/access/resources/menu:crm').json()
    try:
        ok('Disable CRM ancestor via audited configuration',req(a,'PUT','/api/admin/access/resources/menu:crm',{**menu['resource'],'enabled':False,'rules':menu['rules']}))
        ok('Ancestor menu revocation blocks list',req(e,'GET','/api/crm/records/customers'),403)
        ok('Ancestor menu revocation blocks file',req(e,'GET',f"/api/crm/records/customers/{c['id']}/files/{attachment['id']}"),403)
    finally:
        now=req(a,'GET','/api/admin/access/resources/menu:crm').json()
        ok('Restore menu grants',req(a,'PUT','/api/admin/access/resources/menu:crm',{**menu['resource'],'version':now['resource']['version'],'rules':menu['rules']}))
    with revoked_role_permission(sql,'EMPLOYEE','crm:contact:read'):
        redacted=ok('Contact grant rechecked',req(e,'GET',f"/api/crm/records/customers/{c['id']}"))
        check('Phone removed from response','phone' not in redacted['data'])
    batch={'requestId':str(uuid.uuid4()),'rows':[{'name':prefix+' import 1','region':'深圳'},{'name':prefix+' import 2'}],'commit':False}
    preview=ok('Import validation without write',req(a,'POST','/api/crm/import/customers',batch));check('Import preview valid',preview['valid'])
    batch['commit']=True
    imported=ok('Import atomic commit',req(a,'POST','/api/crm/import/customers',batch))
    retry=ok('Import retry returns stored result',req(a,'POST','/api/crm/import/customers',batch));check('Import retries do not duplicate',retry==imported)
    ok('Import same key changed content rejected',req(a,'POST','/api/crm/import/customers',{**batch,'rows':[{'name':prefix+' other'}]}),409)
    badrows=[{'name':prefix+' atomic valid'},{'name':prefix+' atomic invalid','unsupported':True}]
    ok('Invalid import fails all rows',req(a,'POST','/api/crm/import/customers',{'requestId':str(uuid.uuid4()),'rows':badrows,'commit':True}),400)
    check('No partial import row',sql('SELECT count(*) FROM crm_record WHERE name='+literal(prefix+' atomic valid'))=='0')
    source,_=create('customers',{},name=prefix+' merge source');target,_=create('customers',{},name=prefix+' merge target')
    child,_=create('contacts',{'position':'验收'},source['id'])
    merge={'source':source['id'],'sourceVersion':source['version'],'target':target['id'],'targetVersion':target['version'],'requestId':str(uuid.uuid4())}
    ok('Merge source into retained target',req(a,'POST','/api/admin/crm/merge',merge))
    check('Merge preserves linked business',detail(child)['customer_id']==target['id'])
    check('Merge keeps source history',detail(source)['archived'])
    ok('Merge retry idempotent',req(a,'POST','/api/admin/crm/merge',merge))
    activity,_=create('activities',{'method':'电话','due_date':'2026-10-23','result':'验收沟通'},c['id'],e)
    body={'version':activity['version'],'requestId':str(uuid.uuid4()),'status':'已完成'}
    path=f"/api/crm/records/activities/{activity['id']}/transition"
    ok('Complete follow-up',req(e,'POST',path,body));ok('Transition durable retry',req(e,'POST',path,body))
    check('Customer follow time updated',bool(detail(c,e)['last_follow_at']))
    prod,_=create('products',{'sku':prefix,'unit':'片','price':'8.15','currency':'CNY','tax_rate':13})
    q,_=create('quotes',{'currency':'CNY','valid_until':'2027-12-31','items':[{'product':prod['id'],'quantity':10,'price':'8.15','discount':5,'tax':13}]},c['id'],e)
    fid='crmext_'+uuid.uuid4().hex[:8]
    fields=['title','kind','customer','amount','currency','summary']
    definition={'modelId':'crm_approval','modelVersion':1,'nodes':[{'id':'napprove','name':'CRM 链路验收','condition':None,'approver':{'type':'USER','id':'admin','includeDescendants':False},'fields':{f:'READ' for f in fields},'before':['VALIDATE_FORM'],'after':['RECORD_CHECKPOINT']}],'beforeSubmit':['VALIDATE_FORM'],'afterComplete':['WRITE_STATUS']}
    f=ok('Create integration approval',req(a,'POST','/api/admin/flow-designs',{'categoryId':category_id('flows'),'id':fid,'name':prefix,'definition':definition}))
    ok('Publish integration approval',req(a,'POST',f'/api/admin/flow-designs/{fid}/publish',{'version':f['version']}))
    grant=req(a,'GET','/api/admin/access/resources/flow:'+fid+':start').json()['resource']
    ok('Grant fixture start',req(a,'PUT','/api/admin/access/resources/flow:'+fid+':start',{**grant,'rules':[{'subjectType':'ROLE','subjectId':r,'minLevel':0,'maxLevel':100,'includeDescendants':False} for r in ['ADMIN','EMPLOYEE']]}))
    listed=ok('Admin module-specific workflow list',req(a,'GET','/api/admin/lists/flows?modelId=crm_approval&pageSize=1000'))
    check('Workflow deep link filter',fid in [row['id'] for row in listed['items']])
    old=next(x for x in req(a,'GET','/api/admin/crm/configs').json() if x['key']=='trade');settings=json.loads(json.dumps(old['data']))
    active=[]
    def approve(r,decision='APPROVE'):
        r=ok('Submit '+r['kind'],cmd(r,'submit',{'reason':'CRM 扩展验收'},e));runid=r['approvals'][0]['run_id'];active.append(runid)
        run=ok('Open '+r['kind']+' approval',req(a,'GET','/api/flows/runs/'+runid))
        ok('Decide '+decision,req(a,'POST',f'/api/flows/runs/{runid}/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':decision,'comment':'验收决定','patch':{}}))
        if decision!='RETURN':active.remove(runid)
        return detail(r,e),runid
    def generate(r,target):
        path=f"/api/crm/records/{r['kind']}/{r['id']}/generate/{target}";body={'version':r['version'],'requestId':str(uuid.uuid4())}
        result=ok('Generate '+target,req(e,'POST',path,body));check('Generated source retained',result['source_id']==r['id'])
        check('Conversion retry same record',ok('Retry '+target,req(e,'POST',path,body))['id']==result['id'])
        ok('Duplicate successor blocked',req(e,'POST',path,{**body,'requestId':str(uuid.uuid4())}),409)
        return result
    try:
        settings['workflows'].update({k:fid for k in ['quotes','contracts','orders','invoices','samples','registrations']})
        ok('Configure real approval chain',req(a,'PUT','/api/admin/crm/configs/trade',{'version':old['version'],'data':settings}))
        q,runid=approve(q,'RETURN')
        returned=ok('Read returned CRM run',req(e,'GET','/api/flows/runs/'+runid))
        check('CRM snapshot cannot generic resubmit',not returned['canResubmit'] and returned['crmPath'].endswith(q['id']))
        ok('Returned business cannot edit',t.edit(q,q['data'],e),409)
        ok('Cancel returned snapshot',req(e,'POST',f'/api/flows/runs/{runid}/cancel-returned',{'version':returned['version'],'recordVersion':returned['recordVersion'],'reason':'验收重新报价'}));active.remove(runid)
        q=detail(q,e);check('Returned cancellation releases business',q['status']=='已拒绝')
        q,_=approve(q);q=ok('Confirm quoted prices',cmd(q,'transition',{'status':'已确认'},e))
        contract=generate(q,'contracts');contract,_=approve(contract)
        contract=ok('Sign approved contract',cmd(contract,'transition',{'status':'待签署'},e))
        contract=ok('Start contract fulfillment',cmd(contract,'transition',{'status':'履行中'},e))
        order=generate(contract,'orders');check('Order amount copied exactly',order['data']['amount']==q['data']['amount'])
        order,_=approve(order);receivable=generate(order,'receivables');invoice=generate(order,'invoices')
        invoice,_=approve(invoice);invoice=ok('Confirm invoice record',cmd(invoice,'transition',{'status':'已开票'},e))
        payment,_=create('payments',{'receivable':receivable['id'],'amount':receivable['data']['amount'],'currency':'CNY','paid_date':'2026-10-23'},c['id'],a)
        check('Full collection closes receivable',detail(receivable,e)['status']=='已结清')
        ok('Invalid pool rejected',cmd(detail(c,e),'ownership',{'owner':None,'poolId':str(uuid.uuid4()),'securityLevel':0,'members':[]}),400)
    finally:
        for rid in active:
            current=req(a,'GET','/api/flows/runs/'+rid)
            if current.status_code!=200:continue
            run=current.json()
            if run['status']=='PENDING':req(a,'POST',f'/api/flows/runs/{rid}/decision',{'version':run['version'],'recordVersion':run['recordVersion'],'taskId':run['taskId'],'decision':'REJECT','comment':'关闭验收夹具','patch':{}})
            elif run['status']=='RETURNED':
                own=req(e,'GET','/api/flows/runs/'+rid).json();req(e,'POST',f'/api/flows/runs/{rid}/cancel-returned',{'version':own['version'],'recordVersion':own['recordVersion'],'reason':'关闭验收夹具'})
        current=next(x for x in req(a,'GET','/api/admin/crm/configs').json() if x['key']=='trade')
        ok('Restore trade configuration',req(a,'PUT','/api/admin/crm/configs/trade',{'version':current['version'],'data':old['data']}))
    out=ROOT/'docs/verification/crm';(out/'extended.json').write_text(json.dumps({'prefix':prefix,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS extended CRM checks:',len(checks))

if __name__=='__main__':main()
