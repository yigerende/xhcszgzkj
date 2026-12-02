"""Menu CRUD on local development DB; restores the original start-page binding and deletes fixture menus."""
import json,uuid,copy
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,client,check,checks
from audit import sql,literal,events,result

def main():
    check('Isolated local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');prefix='MENU-'+uuid.uuid4().hex[:8]
    fixtures=[];original=None
    def body(name,**values):return {'name':name,'kind':'TOP_MENU','parentId':None,'pageKey':None,'icon':'grid','sortOrder':10,'enabled':True,'minLevel':0,'description':'菜单验收记录',**values}
    def create(name,**values):
        r=call(admin,'POST','/api/admin/menus',json=body(name,**values));check('Create menu '+name,r.status_code==200)
        fixtures.append(r.json()['id']);return r.json()['id']
    def get(id):
        r=call(admin,'GET','/api/admin/menus/'+id);assert r.status_code==200,r.status_code;return r.json()
    def update(id,**values):
        r=call(admin,'PUT','/api/admin/menus/'+id,json={**get(id),**values});check('Update menu '+id,r.status_code==200);return r
    def delete(id):
        r=call(admin,'DELETE','/api/admin/menus/'+id,params={'version':get(id)['version']});check('Delete menu '+id,r.status_code==200);return r
    def grant(id):
        p=call(admin,'GET','/api/admin/access/resources/'+id).json()
        r=call(admin,'PUT','/api/admin/access/resources/'+id,json={**p['resource'],'rules':[{'subjectType':'ALL','subjectId':'*','includeDescendants':False,'minLevel':0,'maxLevel':100}]})
        assert r.status_code==200
    def resolve(session,path):return call(session,'GET','/api/navigation/resolve',params={'path':path})
    try:
        catalog=call(admin,'GET','/api/admin/menus/pages')
        check('Registered page catalogue available',catalog.status_code==200 and any(p['key']=='workspace' for p in catalog.json()['pages']))
        check('Anonymous menu query rejected',call(client(),'GET','/api/admin/menus').status_code==401)
        check('Employee menu query rejected',call(employee,'GET','/api/admin/menus').status_code==403)
        check('Employee menu creation rejected',call(employee,'POST','/api/admin/menus',json=body(prefix+'-denied')).status_code==403)
        no_csrf=client();no_csrf.cookies.update(admin.cookies)
        check('CSRF required for menu changes',call(no_csrf,'POST','/api/admin/menus',json=body(prefix+'-csrf')).status_code==403)
        top=create(prefix+'顶部')
        check('Empty top not exposed to portal',not any(m['id']==top for m in call(admin,'GET','/api/auth/me').json()['menus']))
        side=create(prefix+'工作台',kind='SIDE_MENU',parentId=top,pageKey='workspace')
        path=get(side)['path']
        check('Generated workspace path is live',resolve(admin,path).status_code==200)
        check('Initial grant limited to administrators',resolve(employee,path).status_code==403)
        check('Employee cannot edit menu',call(employee,'PUT','/api/admin/menus/'+side,json=get(side)).status_code==403)
        check('Employee cannot delete menu',call(employee,'DELETE','/api/admin/menus/'+side,params={'version':get(side)['version']}).status_code==403)
        grant(top);grant(side)
        check('Explicit grants expose new menu without re-login',resolve(employee,path).status_code==200)
        query=call(admin,'GET','/api/admin/menus',params={'q':prefix+'工作台'}).json()
        check('Search retains matching child and ancestor',{r['id'] for r in query}=={top,side})
        check('Search length validated',call(admin,'GET','/api/admin/menus',params={'q':'a'*101}).status_code==400)
        before=get(side)
        edited=update(side,name=prefix+'工作台更新',description='已更新的栏目用途',icon='briefcase',sortOrder=1,minLevel=11)
        changes=next(e for e in events(edited) if e['stage']=='BUSINESS')['changes']
        check('Menu edits capture safe before-after',{'name','icon','sortOrder','minLevel','description'}<={c['field'] for c in changes})
        check('Metadata level changes enforce access',resolve(employee,path).status_code==403)
        check('Stale metadata update rejected',call(admin,'PUT','/api/admin/menus/'+side,json=before).status_code==409)
        check('Stale delete rejected',call(admin,'DELETE','/api/admin/menus/'+side,params={'version':before['version']}).status_code==409)
        update(side,minLevel=0,enabled=False)
        check('Disabled menu removed from portal',resolve(employee,path).status_code==403)
        update(side,enabled=True)
        check('Enabled menu becomes accessible',resolve(employee,path).status_code==200)
        another=create(prefix+'另一模块',sortOrder=1)
        update(side,parentId=another)
        check('Moving menu enforces destination parent policy',resolve(employee,path).status_code==403)
        grant(another)
        check('Moving menu retains route and own grants',get(side)['path']==path and resolve(employee,path).status_code==200)
        check('Nonempty top deletion blocked',call(admin,'DELETE','/api/admin/menus/'+another,params={'version':get(another)['version']}).status_code==409)
        update(side,enabled=False)
        check('Disabled children still protect parent deletion',call(admin,'DELETE','/api/admin/menus/'+another,params={'version':get(another)['version']}).status_code==409)
        update(side,enabled=True)
        for invalid in [body(prefix,kind='SIDE_MENU',parentId='menu:missing',pageKey='workspace'),body(prefix,kind='SIDE_MENU',parentId=top,pageKey='javascript:alert'),body(prefix,parentId=top),body(prefix,icon='unknown'),body(prefix,sortOrder=-1),body(prefix,minLevel=101)]:
            check('Invalid menu shape or binding rejected',call(admin,'POST','/api/admin/menus',json=invalid).status_code==400)
        check('Menu kind immutable',call(admin,'PUT','/api/admin/menus/'+side,json={**get(side),'kind':'TOP_MENU','parentId':None,'pageKey':None}).status_code==400)
        check('Function cannot be deleted through menu API',call(admin,'DELETE','/api/admin/menus/org:write',params={'version':1}).status_code==404)
        check('Existing page cannot have duplicate active bindings',call(admin,'POST','/api/admin/menus',json=body(prefix,kind='SIDE_MENU',parentId=top,pageKey='start')).status_code==409)
        snapshot=get(side)
        with ThreadPoolExecutor(max_workers=2) as pool:
            def competing(_):
                session=client();session.cookies.update(admin.cookies);session.headers.update(admin.headers)
                return call(session,'PUT','/api/admin/menus/'+side,json=snapshot).status_code
            statuses=list(pool.map(competing,range(2)))
        check('Concurrent edits have one winner',sorted(statuses)==[200,409])
        # A page binding, not a historical fixed menu ID, controls the business API.
        original=get('menu:workflow:start')
        update(original['id'],pageKey='workspace')
        check('Unbound business page loses functional authority','workflow:start' not in call(employee,'GET','/api/auth/me').json()['permissions'])
        check('Unbound business API denied',call(employee,'POST','/api/workflow/requests',json={'title':prefix+'不应提交','description':'验收'}).status_code==403)
        bound=create(prefix+'申请入口',kind='SIDE_MENU',parentId=another,pageKey='start')
        check('New binding respects initial scope','workflow:start' not in call(employee,'GET','/api/auth/me').json()['permissions'])
        grant(bound)
        check('Business authority follows new menu binding','workflow:start' in call(employee,'GET','/api/auth/me').json()['permissions'])
        update(another,minLevel=60)
        check('Rebound function still requires parent clearance','workflow:start' not in call(employee,'GET','/api/auth/me').json()['permissions'])
        update(another,minLevel=0)
        delete(bound)
        check('Deleting bound menu denies API and route','workflow:start' not in call(employee,'GET','/api/auth/me').json()['permissions'] and resolve(employee,'/requests/new').status_code==403)
        rebound=create(prefix+'重新创建申请入口',kind='SIDE_MENU',parentId=another,pageKey='start');grant(rebound)
        check('Recreated page binding works without code changes',resolve(employee,'/requests/new').status_code==200 and 'workflow:start' in call(employee,'GET','/api/auth/me').json()['permissions'])
        state=get(side)
        try:
            sql("CREATE FUNCTION menu_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='BUSINESS' AND ((NEW.resource_id="+literal(side)+" AND NEW.action IN ('menu:update','menu:delete')) OR (NEW.action='menu:create' AND NEW.object_name="+literal(prefix+'-fault-create')+")) THEN RAISE EXCEPTION 'menu acceptance'; END IF; RETURN NEW; END $$; CREATE TRIGGER menu_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION menu_acceptance_fault()")
            failed=call(admin,'PUT','/api/admin/menus/'+side,json={**state,'name':prefix+'不应保存'})
            check('Audit failure rolls back menu update',failed.status_code==503 and get(side)==state)
            result(failed,'FAILURE','AUDIT_UNAVAILABLE')
            failed=call(admin,'DELETE','/api/admin/menus/'+side,params={'version':state['version']})
            check('Audit failure rolls back menu deletion',failed.status_code==503 and get(side)==state)
            failed=call(admin,'POST','/api/admin/menus',json=body(prefix+'-fault-create'))
            check('Audit failure rolls back menu creation',failed.status_code==503 and call(admin,'GET','/api/admin/menus',params={'q':prefix+'-fault-create'}).json()==[])
        finally:sql('DROP TRIGGER IF EXISTS menu_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS menu_acceptance_fault()')
        version=get(side)['version'];deleted=delete(side)
        check('Deleted menu query returns 404',call(admin,'GET','/api/admin/menus/'+side).status_code==404)
        check('Deleted rule editor returns 404',call(admin,'GET','/api/admin/access/resources/'+side).status_code==404)
        check('Deleted menu cannot be edited',call(admin,'PUT','/api/admin/menus/'+side,json={**state,'version':version+1}).status_code==404)
        check('Deleted menu cannot be granted through old API',call(admin,'PUT','/api/admin/access/resources/'+side,json={**state,'version':version+1,'rules':[]}).status_code==404)
        check('Deleted menu denied in existing session',resolve(employee,path).status_code==403)
        check('Deleted menu not resurrected by repeat delete',call(admin,'DELETE','/api/admin/menus/'+side,params={'version':version}).status_code==404)
        check('Delete leaves business audit evidence',any(e['stage']=='BUSINESS' and e['action']=='menu:delete' for e in events(deleted)))
        check('Logical deletion preserves audit identity',sql('SELECT count(*) FROM access_resource WHERE id='+literal(side)+' AND deleted_at IS NOT NULL')=='1')
    finally:
        # Children first, then tops. Never touch menus outside this run's exact IDs.
        for kind in ['SIDE_MENU','TOP_MENU']:
            for id in reversed(fixtures):
                r=call(admin,'GET','/api/admin/menus/'+id)
                if r.status_code==200 and r.json()['kind']==kind:
                    deleted=call(admin,'DELETE','/api/admin/menus/'+id,params={'version':r.json()['version']})
                    if deleted.status_code!=200:raise RuntimeError('Fixture cleanup failed: '+id)
        if original:
            r=call(admin,'PUT','/api/admin/menus/'+original['id'],json={**original,'version':get(original['id'])['version']})
            if r.status_code!=200:raise RuntimeError('Original page binding restore failed')
        check('Fixture menus removed',call(admin,'GET','/api/admin/menus',params={'q':prefix}).json()==[])
        check('Original workflow start authority restored','workflow:start' in call(employee,'GET','/api/auth/me').json()['permissions'])
    print(str(len(checks))+' menu checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:(ROOT/'docs/verification/menu-acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
