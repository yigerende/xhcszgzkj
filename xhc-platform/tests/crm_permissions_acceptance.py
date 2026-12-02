"""Real CRM authorization with disposable identities; never changes existing employee grants."""
import json,time,uuid,csv,io
from smoke import ROOT,call
from engine_regression_support import EngineCase
from cleanup_test_data import tx,values,rows,event,sql
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/crm-permissions'

def main():
 ids=[];jobs=[]
 with EngineCase(OUT) as t:
  owner,u=t.employee();reader,v=t.employee();outsider,w=t.employee()
  for who in [owner,reader,outsider]:
   p=next(p for p in t.req('GET','/admin/access/options')['users'] if p['username']==who)
   t.req('PUT','/admin/access/users/'+who,dict(orgId=p['orgId'],securityLevel=30,version=p['version'],roles=[],positions=[]))
   for kind in ['customers','contacts','opportunities']:
    for action in ['read','create','edit','export']:t.grant('crm:'+kind+':'+action,who)
   t.grant('browser:sys_crm_customers:use',who)
  t.grant('crm:contact:write',owner);t.grant('crm:contact:read',owner)
  t.grant('crm:financial:write',owner);t.grant('crm:financial:read',owner)
  def create(kind,name,data,customer=None):
   r=t.req('POST','/crm/records/'+kind,dict(requestId=str(uuid.uuid4()),name=name,customerId=customer,securityLevel=0,data=data),u);ids.append(r['id']);(OUT/'fixture-ids.json').write_text(json.dumps(ids),'utf8');return r
  def detail(row,session=u):return t.req('GET','/crm/records/'+row['kind']+'/'+row['id'],session=session)
  def edit(row,data,session=u):return call(session,'PUT','/api/crm/records/'+row['kind']+'/'+row['id'],json=dict(version=row['version'],name=row['name'],data=data,customerId=row.get('customer_id'),securityLevel=row['security_level']))
  def members(row,items,session=u,version=None):return call(session,'POST','/api/crm/customers/'+row['id']+'/members',json=dict(version=row['version'] if version is None else version,requestId=str(uuid.uuid4()),members=items))
  try:
   c=create('customers','TEMP CRM 权限 '+t.tag,{'level':'B 重点客户','phone':'13912349876','email':'private@example.invalid'})
   contact=create('contacts','TEMP 联系人 '+t.tag,{'phone':'13912349877'},c['id'])
   opp=create('opportunities','TEMP 商机 '+t.tag,{'amount':'13579.00','currency':'CNY','expected_date':'2027-01-01','need':'临时验收'},c['id'])
   t.check('Unrelated employee cannot list or open customer',t.req('GET','/crm/records/customers?q='+t.tag,session=v)['total']==0 and call(v,'GET','/api/crm/records/customers/'+c['id']).status_code==404)
   t.check('Unauthorized direct record edit rejected',edit(c,{},v).status_code==404)
   t.check('Member maintenance has independent authority',members(c,[]).status_code==403)
   t.grant('crm:share',owner);r=members(c,[{'username':reader,'canEdit':False}]);t.check('Owner can add readonly collaborator',r.status_code==200);c=detail(c)
   shared=detail(c,v);t.check('Shared read excludes phone and email',shared['canEdit'] is False and 'phone' not in shared['data'] and 'email' not in shared['data'])
   t.check('Read-only collaborator cannot edit',edit(c,{},v).status_code==404)
   t.check('Related contact readable but sensitive field filtered','phone' not in detail(contact,v)['data'])
   t.check('Related opportunity amount filtered','amount' not in detail(opp,v)['data'])
   for kind,q in [('customers','13912349876'),('opportunities','13579')]:t.check('Search cannot infer hidden '+kind,t.req('GET','/crm/records/'+kind+'?q='+q,session=v)['total']==0)
   r=t.req('GET','/browsers/sys_crm_customers/records?version=1&q='+t.tag,session=w);t.check('Customer browser enforces record scope',r['total']==0)
   r=members(c,[{'username':reader,'canEdit':True}]);t.check('Collaboration can explicitly allow editing',r.status_code==200);c=detail(c)
   changed=edit(shared,{'region':'深圳'},v);t.check('Stale collaboration version cannot overwrite',changed.status_code==409)
   changed=edit(detail(c,v),{'region':'深圳'},v);t.check('Editable collaborator can change permitted field',changed.status_code==200);c=detail(c)
   t.check('Editable collaborator cannot change hidden sensitive field',edit(c,{'phone':'13912340000'},v).status_code==403)
   t.check('Collaboration authority does not permit transfer',call(u,'POST','/api/crm/customers/'+c['id']+'/ownership',json=dict(version=c['version'],requestId=str(uuid.uuid4()),owner=reader,members=[],securityLevel=0)).status_code==403)
   r=t.req('POST','/exports',dict(requestId=str(uuid.uuid4()),specification=dict(source='CRM',id='customers',q=t.tag,tab='all')),v);jobs.append(r['id'])
   for _ in range(60):
    r=t.req('GET','/exports/'+r['id'],session=v)
    if r['status'] not in ['PENDING','RUNNING']:break
    time.sleep(.2)
   assert r['status']=='READY',r
   downloaded=call(v,'GET','/api/exports/'+r['id']+'/download');t.check('Export filters hidden fields and unauthorized rows',downloaded.status_code==200 and '13912349876' not in downloaded.text and len(list(csv.reader(io.StringIO(downloaded.content.decode('utf-8-sig')))))==2)
   t.check('Remove collaborator succeeds',members(c,[]).status_code==200);c=detail(c)
   t.check('Revocation takes effect on existing session',call(v,'GET','/api/crm/records/customers/'+c['id']).status_code==404 and t.req('GET','/crm/records/customers?q='+t.tag,session=v)['total']==0)
   t.check('Old prepared export cannot bypass revoked sharing',call(v,'GET','/api/exports/'+r['id']+'/download').status_code in [400,403])
   t.grant('crm:scope:department:read',reader);t.check('Department read grants same-department customer',detail(c,v)['id']==c['id']);t.check('Department read does not grant edit',edit(c,{},v).status_code==404);t.grant('crm:scope:department:read',reader,False)
   t.grant('crm:scope:all:read',reader);t.check('Explicit all read opens customer',detail(c,v)['id']==c['id']);t.grant('crm:scope:all:read',reader,False)
   t.grant('crm:customers:read',reader,False);t.check('Removed functional permission rejects list',call(v,'GET','/api/crm/records/customers').status_code==403)
   t.check('Permission catalogue filters server-side with exact totals',all(x['id'].startswith('crm:customers:') for x in t.req('GET','/admin/lists/resources?prefix=crm:customers:')['items']))
   t.check('Employee cannot maintain admin permissions',call(v,'GET','/api/admin/lists/resources?prefix=crm:').status_code==403)
  finally:
   if jobs:sql('DELETE FROM business_export_job WHERE id IN ('+values(jobs)+')')
   if ids:
    saved=rows('SELECT id,kind,version,archived FROM crm_record WHERE id IN ('+values(ids)+')');(OUT/'cleanup-crm.json').write_text(json.dumps(saved,default=str),'utf8')
    tx('UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ('+values(ids)+') AND NOT archived;'+event({'id':t.fx.id},'crm-record',ids))
    assert sql('SELECT count(*) FROM crm_record WHERE id IN ('+values(ids)+') AND NOT archived')=='0'
if __name__=='__main__':main()
