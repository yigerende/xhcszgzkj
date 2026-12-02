"""Atomic menu moves against the isolated local database. Restores live menu layout in finally."""
import json, uuid, builtins
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT, login, call, client, check, checks
from audit import sql, literal, events, result

def main():
    check('Isolated local database',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');prefix='DRAG-'+uuid.uuid4().hex[:8];fixtures=[]
    def all():
        r=call(admin,'GET','/api/admin/menus');assert r.status_code==200;return r.json()
    def get(id):return next(m for m in all() if m['id']==id)
    original={m['id']:m for m in all()}
    def payload(id,parent=None,before=None):return {'id':id,'parentId':parent,'beforeId':before,'versions':[{'id':m['id'],'version':m['version']} for m in all()]}
    def move(id,parent=None,before=None,expected=200):
        r=call(admin,'POST','/api/admin/menus/move',json=payload(id,parent,before));check('Move status '+str(expected),r.status_code==expected);return r
    def create(name,parent=None,enabled=True):
        r=call(admin,'POST','/api/admin/menus',json={'name':prefix+name,'kind':'SIDE_MENU' if parent else 'TOP_MENU','parentId':parent,'pageKey':'workspace' if parent else None,'icon':'grid','sortOrder':9000,'enabled':enabled,'minLevel':0,'description':'拖动菜单验收夹具'})
        assert r.status_code==200,r.text;id=r.json()['id'];fixtures.append(id);return id
    def grant(id):
        p=call(admin,'GET','/api/admin/access/resources/'+id).json()
        r=call(admin,'PUT','/api/admin/access/resources/'+id,json={**p['resource'],'rules':[{'subjectType':'ALL','subjectId':'*','includeDescendants':False,'minLevel':0,'maxLevel':100}]});assert r.status_code==200
    def ordered(parent):return [m['id'] for m in all() if m['parentId']==parent]
    def resolve(path):return call(employee,'GET','/api/navigation/resolve',params={'path':path}).status_code
    def rules(id):return call(admin,'GET','/api/admin/access/resources/'+id).json()['rules']
    try:
        a=create('模块A');b=create('模块B');c=create('空目录C')
        one=create('页面一',a);two=create('页面二',a);hidden=create('停用页',a,False)
        grant(a);grant(one);path=get(one)['path'];own_rules=rules(one)
        data=payload(one,a,two)
        denied=call(employee,'POST','/api/admin/menus/move',json=data)
        check('Employee move denied',denied.status_code==403)
        check('Denied move has explicit audit',any(e['action']=='menu:move' and e['outcome']=='DENIED' for e in events(denied)))
        check('Anonymous move denied',call(client(),'POST','/api/admin/menus/move',json=data).status_code in (401,403))
        no_csrf=client();no_csrf.cookies.update(admin.cookies)
        check('Move requires CSRF',call(no_csrf,'POST','/api/admin/menus/move',json=data).status_code==403)
        move(one,a,two)
        check('Sibling placement persists',ordered(a).index(one)+1==ordered(a).index(two))
        move(hidden,a,one)
        check('Disabled siblings included in reorder',ordered(a)[0]==hidden and not get(hidden)['enabled'])
        unchanged=all();noop=move(hidden,a,one)
        check('No-op does not change versions',not noop.json()['moved'] and all()==unchanged)
        moved=move(one,b)
        check('Cross-parent movement keeps path and own policy',get(one)['parentId']==b and get(one)['path']==path and rules(one)==own_rules)
        check('New parent authorization enforced immediately',resolve(path)==403)
        grant(b);check('Existing session gains destination access',resolve(path)==200)
        changes=next(e for e in events(moved) if e['stage']=='BUSINESS')['changes']
        check('Move audit includes source and destination parent',any(x['field']==one and x['before']['parentId']==a and x['after']['parentId']==b for x in changes))
        move(one,None,b)
        check('Page promotes to clickable top without losing route',get(one)['kind']=='TOP_MENU' and get(one)['path']==path and resolve(path)==200)
        check('Promoted page appears in top navigation',any(m['id']==one and m['kind']=='TOP_MENU' for m in call(employee,'GET','/api/auth/me').json()['menus']))
        move(one,a,two)
        check('Page demotes and retains its identity',get(one)['kind']=='SIDE_MENU' and get(one)['path']==path and rules(one)==own_rules)
        move(c,b)
        check('Empty directory demotes to actual workspace page',get(c)['kind']=='SIDE_MENU' and get(c)['pageKey']=='workspace' and get(c)['path'])
        move(c)
        check('Demoted directory can be promoted again',get(c)['kind']=='TOP_MENU' and get(c)['pageKey']=='workspace')
        children=[get(i) for i in (one,two,hidden)]
        move(a,None,b)
        check('Reordered module retains its full subtree',[get(i) for i in (one,two,hidden)]==children)
        state=all()
        for id,parent,before in [(a,a,None),(a,one,None),(one,one,None),(one,b,two),(one,a,one),(one,'org:read',None)]:
            move(id,parent,before,400)
        check('Invalid moves leave full tree unchanged',all()==state)
        move('org:read',None,None,404)
        data=payload(one,a);data['versions'].append(data['versions'][0])
        check('Duplicate snapshot rejected',call(admin,'POST','/api/admin/menus/move',json=data).status_code==400)
        data=payload(one,a);data['versions'].pop()
        check('Incomplete snapshot rejected',call(admin,'POST','/api/admin/menus/move',json=data).status_code==409)
        data=payload(one,a);data['versions'][0]['version']=None
        check('Malformed version rejected',call(admin,'POST','/api/admin/menus/move',json=data).status_code==400)
        stale=payload(one,b);grant(a)
        check('Concurrent grant changes reject stale move',call(admin,'POST','/api/admin/menus/move',json=stale).status_code==409)
        stale=payload(one,b);extra=create('并发新增',b)
        check('Concurrent additions reject stale move',call(admin,'POST','/api/admin/menus/move',json=stale).status_code==409)
        stale=payload(one,b)
        with ThreadPoolExecutor(max_workers=2) as pool:
            def compete(_):
                session=client();session.cookies.update(admin.cookies);session.headers.update(admin.headers)
                return call(session,'POST','/api/admin/menus/move',json=stale).status_code
            outcomes=list(pool.map(compete,range(2)))
        check('Concurrent moves have exactly one winner',sorted(outcomes)==[200,409])
        # A real business function must continue to follow its bound menu through both kinds.
        start='menu:workflow:start';start_path=get(start)['path']
        move(start,None,b)
        check('Promoted business page preserves functional access','workflow:start' in call(employee,'GET','/api/auth/me').json()['permissions'] and resolve(start_path)==200)
        duplicate=call(admin,'POST','/api/admin/menus',json={**get(start),'name':prefix+'重复页面','kind':'SIDE_MENU','parentId':b})
        check('Unique page binding includes promoted top pages',duplicate.status_code==409)
        denied_parent=create('受限目录')
        move(start,denied_parent)
        check('Demoted function requires new parent','workflow:start' not in call(employee,'GET','/api/auth/me').json()['permissions'] and resolve(start_path)==403)
        check('Demoted business API rejects old session',call(employee,'POST','/api/workflow/requests',json={'title':prefix+'禁止写入','description':'不应提交'}).status_code==403)
        move(start,original[start]['parentId'])
        check('Returning business page restores function','workflow:start' in call(employee,'GET','/api/auth/me').json()['permissions'])
        state=all()
        try:
            sql("CREATE FUNCTION menu_move_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='BUSINESS' AND NEW.action='menu:move' AND NEW.resource_id="+literal(one)+" THEN RAISE EXCEPTION 'menu move acceptance'; END IF; RETURN NEW; END $$; CREATE TRIGGER menu_move_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION menu_move_fault()")
            failed=call(admin,'POST','/api/admin/menus/move',json=payload(one,a,two))
            check('Audit failure rolls back all moved and reordered rows',failed.status_code==503 and all()==state)
            result(failed,'FAILURE','AUDIT_UNAVAILABLE')
        finally:sql('DROP TRIGGER IF EXISTS menu_move_fault ON audit_event; DROP FUNCTION IF EXISTS menu_move_fault()')
        data=payload(extra,a);r=call(admin,'DELETE','/api/admin/menus/'+extra,params={'version':get(extra)['version']});assert r.status_code==200
        check('Deleted source cannot be moved',call(admin,'POST','/api/admin/menus/move',json=data).status_code==404)
    finally:
        sql('DROP TRIGGER IF EXISTS menu_move_fault ON audit_event; DROP FUNCTION IF EXISTS menu_move_fault()')
        for id,before in original.items():
            now=get(id)
            if (now['kind'],now['parentId'])!=(before['kind'],before['parentId']):
                r=call(admin,'POST','/api/admin/menus/move',json=payload(id,before['parentId']));assert r.status_code==200
        for kind in ['SIDE_MENU','TOP_MENU']:
            for id in reversed(fixtures):
                found=next((m for m in all() if m['id']==id),None)
                if found and found['kind']==kind:
                    r=call(admin,'DELETE','/api/admin/menus/'+id,params={'version':found['version']});assert r.status_code==200,r.text
        for id,before in original.items():
            now=get(id)
            if any(now[k]!=before[k] for k in ['sortOrder','parentId','kind','pageKey','path']):
                r=call(admin,'PUT','/api/admin/menus/'+id,json={**before,'version':now['version']});assert r.status_code==200,r.text
        check('Original menu layout restored',builtins.all({k:v for k,v in m.items() if k!='version'}=={k:v for k,v in original[m['id']].items() if k!='version'} for m in all()))
    print(str(len(checks))+' menu move checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:(ROOT/'docs/verification/menu-move-acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
