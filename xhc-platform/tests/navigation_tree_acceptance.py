"""Hierarchy, sibling paging, fresh route authorization and transactional audit on local DB."""
import json,uuid
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
from access_fixtures import revoked_role_permission
TAG=uuid.uuid4().hex[:7];OUT=ROOT/'docs/verification/navigation-tree';OUT.mkdir(parents=True,exist_ok=True)
a=None;created=[]
def req(method,path,body=None,status=200):
 r=call(a,method,path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status)
 return r.json()
def create(kind,name,parent=None):
 row=req('POST','/api/admin/engine-categories/'+kind,dict(name=name+' '+TAG,description='隔离层级验收',sortOrder=0,parentId=parent));created.append((kind,row['id']));return row
def update(row,parent,version=None):
 return dict(name=row['name'],description=row['description'],sortOrder=row['sort_order'],version=row['version'] if version is None else version,parentId=parent)
def main():
 global a
 check('Local DB only',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432');a=login('admin')
 check('V27 executed',sql("SELECT count(*) FROM flyway_schema_history WHERE version='27' AND success")=='1')
 root=create('models','层级父');child=create('models','层级子',root['id']);leaf=create('models','层级孙',child['id']);other=create('flows','流程父')
 base='/api/admin/engine-categories/models'
 check('Roots do not mix descendants',child['id'] not in {x['id'] for x in req('GET',base+'?parentId=&q='+TAG)['items']})
 branch=req('GET',base+'?parentId='+root['id']);check('Direct child page and full path',branch['total']==1 and branch['items'][0]['id']==child['id'] and root['name'] in branch['items'][0]['path'])
 excluded=req('GET',base+'?excludeId='+root['id']+'&q='+TAG);check('Parent selector excludes own subtree',excluded['total']==0)
 req('PUT',base+'/'+root['id'],update(root,leaf['id']),400)
 req('PUT',base+'/'+child['id'],update(child,child['id']),400)
 req('PUT',base+'/'+child['id'],update(child,other['id']),400)
 req('PUT',base+'/'+child['id'],update(child,str(uuid.uuid4())),400)
 req('DELETE',base+'/'+root['id']+'?version=1',status=400)
 schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])])
 mid='tree_'+TAG
 req('POST','/api/admin/models',dict(id=mid,name='层级过滤验收 '+TAG,description='隔离验收保留草稿',categoryId=leaf['id'],schema=schema))
 check('Exact filter remains compatible',req('GET','/api/admin/lists/models?categoryId='+root['id'])['total']==0)
 check('Parent includes descendant content explicitly',req('GET','/api/admin/lists/models?categoryId='+root['id']+'&descendants=true')['items'][0]['id']==mid)
 try:
  sql("CREATE FUNCTION tree_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='category:update' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated tree audit failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER tree_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION tree_audit_fail();")
  req('PUT',base+'/'+child['id'],update(child,None),503)
 finally:sql('DROP TRIGGER IF EXISTS tree_audit_fail ON audit_event; DROP FUNCTION IF EXISTS tree_audit_fail();')
 check('Reparenting and version roll back on audit failure',req('GET',base+'/'+child['id'])['parent_id']==root['id'])
 child=req('PUT',base+'/'+child['id'],update(child,None));req('PUT',base+'/'+child['id'],update(child,root['id'],1),409)
 check('Subtree follows reparenting',req('GET','/api/admin/lists/models?categoryId='+root['id']+'&descendants=true')['total']==0)
 req('DELETE',base+'/'+root['id']+'?version=1');created.remove(('models',root['id']))
 req('POST',base,dict(name='已删上级 '+TAG,description='',sortOrder=0,parentId=root['id']),400)
 allmenus=req('GET','/api/admin/menus');crm=[m for m in allmenus if m['parentId']=='menu:crm'];top=req('GET','/api/admin/menus/tree?expand=true')
 check('Default page contains roots only',all(m['parentId'] is None for m in top['items']))
 check('CRM uses five category directories and two direct entries',len(crm)==7 and sum(m['pageKey']=='workspace' for m in crm)==5)
 check('Default CRM expanded independently with own count',top['branches']['menu:crm']['total']==len(crm))
 pages=[m for m in crm if (m['pageKey'] or '').startswith('crm-')]
 for group in crm:
  if group['pageKey']=='workspace':pages+=req('GET','/api/admin/menus/tree?parentId='+group['id'])['items']
 check('All 20 CRM pages retained across three levels',len(pages)==20 and len(set(m['pageKey'] for m in pages))==20)
 for size in [10,50,100,1000]:check('Sibling page size '+str(size),req('GET','/api/admin/menus/tree?parentId=menu:crm&pageSize='+str(size))['pageSize']==size)
 req('GET','/api/admin/menus/tree?pageSize=20',status=400)
 req('GET','/api/admin/menus/tree?parentId=missing',status=404)
 check('Admin route check fresh and allowed',req('GET','/api/auth/navigation?admin=true&path=/models')['allowed'])
 with revoked_role_permission(sql,'ADMIN','models:read'):
  denied=req('GET','/api/auth/navigation?admin=true&path=/models',status=403);check('Denied route retains identity and current grants',denied['target']=='/no-access' and 'models:read' not in denied['user']['permissions'])
 check('Restored grant usable without relogin',req('GET','/api/auth/navigation?admin=true&path=/models')['allowed'])
 enabled=sql("SELECT enabled FROM access_resource WHERE id='menu:crm'")
 try:
  sql("BEGIN; SELECT pg_advisory_xact_lock(82745109); UPDATE access_resource SET enabled=false WHERE id='menu:crm'; COMMIT;")
  req('GET','/api/auth/navigation?path=/crm/customers',status=403)
 finally:sql("BEGIN; SELECT pg_advisory_xact_lock(82745109); UPDATE access_resource SET enabled="+('true' if enabled=='t' else 'false')+" WHERE id='menu:crm'; COMMIT;")
 req('GET','/api/auth/navigation?admin=true&path=/unknown',status=403)
 req('GET','/api/auth/navigation?path=/crm/customers')
 employee=login('employee');r=call(employee,'GET','/api/auth/navigation?admin=true&path=/models');check('Employee cannot use admin navigation',r.status_code==403)
 check('Denied route checks leave denial evidence',int(sql("SELECT count(*) FROM audit_event WHERE action='navigation:check' AND stage='RESULT' AND outcome='DENIED'"))>0)
 for endpoint in ['connectors','extensions']:req('GET','/api/admin/lists/'+endpoint)
 print(len(checks),'checks passed')
if __name__=='__main__':
 try:main()
 finally:
  if a:
   for kind,id in reversed(created):
    row=call(a,'GET','/api/admin/engine-categories/'+kind+'/'+id)
    if row.status_code==200:call(a,'DELETE','/api/admin/engine-categories/'+kind+'/'+id+'?version='+str(row.json()['version']))
  (OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
