"""Scope/level/navigation acceptance on the project-owned development instance only.

Restores edited policies and employee membership in finally; labelled org/position fixtures and audit persist.
"""
import copy,json,uuid
from smoke import ROOT,login,client,call,check,checks
from audit import sql,literal,events,result

def main():
    check('Project-owned database only',sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432')
    admin=login('admin');employee=login('employee');prefix='ACCESS-'+uuid.uuid4().hex[:8]
    snapshots={};profile_before=None
    def fetch(resource):
        r=call(admin,'GET','/api/admin/access/resources/'+resource);assert r.status_code==200,r.status_code
        data=r.json();return {**data['resource'],'rules':data['rules']}
    def save(resource,**changes):
        current=fetch(resource)
        if resource not in snapshots:snapshots[resource]=copy.deepcopy(current)
        r=call(admin,'PUT','/api/admin/access/resources/'+resource,json={**current,**changes})
        check('Save '+resource,r.status_code==200)
        return r
    def rule(kind='ALL',subject='*',children=False,low=0,high=100):
        return {'subjectType':kind,'subjectId':subject,'includeDescendants':children,'minLevel':low,'maxLevel':high}
    def profile(username='employee'):
        return next(u for u in call(admin,'GET','/api/admin/access/options').json()['users'] if u['username']==username)
    def set_profile(**changes):
        p=profile();r=call(admin,'PUT','/api/admin/access/users/employee',json={**p,**changes});check('Update employee access attributes',r.status_code==200);return r
    def allowed(id='menu:knowledge:library'):
        return call(employee,'GET','/api/navigation/access/'+id).status_code==200
    leaf='menu:knowledge:library';parent='menu:knowledge'
    try:
        profile_before=copy.deepcopy(profile())
        me=call(employee,'GET','/api/auth/me').json()
        check('Current identity carries server-filtered two-level menus',any(m['kind']=='TOP_MENU' for m in me['menus']) and any(m['kind']=='SIDE_MENU' for m in me['menus']))
        opts=call(admin,'GET','/api/admin/access/options').json()
        check('Options never expose passwords or credential hashes','password' not in json.dumps(opts).lower())
        check('Employee cannot edit policy',call(employee,'PUT','/api/admin/access/resources/'+leaf,json=fetch(leaf)).status_code==403)
        check('Employee cannot read permission directory',call(employee,'GET','/api/admin/access/options').status_code==403)
        check('Admin page entry authorization accepted',call(admin,'GET','/api/access/check/org:read').status_code==200)
        entry=call(employee,'GET','/api/access/check/forms:write')
        check('Denied admin page entry checked server-side',entry.status_code==403)
        result(entry,'DENIED','RESOURCE_ACCESS_DENIED')
        check('Unknown page resource denied',call(admin,'GET','/api/access/check/unknown:resource').status_code==403)
        check('Anonymous is not ALL',call(client(),'GET','/api/navigation/access/'+leaf).status_code==401)
        set_profile(securityLevel=50)
        save(leaf,rules=[rule(low=40,high=60)])
        check('ALL with matching inclusive level interval',allowed())
        save(leaf,rules=[rule(low=51,high=100)])
        check('Level below lower bound denied',not allowed())
        save(leaf,rules=[rule(low=0,high=49)])
        check('Level above upper bound denied',not allowed())
        save(leaf,rules=[rule(low=50,high=50)])
        check('Equal lower and upper bound allowed',allowed())
        save(leaf,rules=[rule('USER','admin')])
        check('Named employee match required',not allowed())
        save(leaf,rules=[rule('USER','employee')])
        check('Named employee grant works',allowed())
        save(leaf,rules=[rule('ROLE','EMPLOYEE')])
        check('Current role membership works',allowed())
        save(leaf,rules=[rule('ROLE','ADMIN'),rule('USER','employee',low=50,high=50)])
        check('Independent rules are OR, subject and level are AND',allowed())
        def org(name,parent_id,kind):
            r=call(admin,'POST','/api/admin/org',json={'name':prefix+name,'parentId':parent_id,'kind':kind});assert r.status_code==200,r.status_code;return r.json()['id']
        branch=org('验证分部','company','BRANCH');department=org('验证部门',branch,'DEPARTMENT');child=org('验证小组',department,'DEPARTMENT')
        set_profile(orgId=child)
        save(leaf,rules=[rule('DEPARTMENT',department)])
        check('Department exact scope excludes descendants',not allowed())
        save(leaf,rules=[rule('DEPARTMENT',department,True)])
        check('Department subtree includes descendant employee',allowed())
        save(leaf,rules=[rule('BRANCH',branch)])
        check('Branch exact scope excludes department employees',not allowed())
        save(leaf,rules=[rule('BRANCH',branch,True)])
        check('Branch subtree includes department employee',allowed())
        position=call(admin,'POST','/api/admin/positions',json={'name':prefix+'验证岗位','orgId':department}).json()['id']
        save(leaf,rules=[rule('POSITION',position)])
        check('Unassigned position does not grant',not allowed())
        set_profile(positions=[position])
        check('Position grant reacts without re-login',allowed())
        set_profile(positions=[])
        check('Position revocation reacts without re-login',not allowed())
        save(leaf,rules=[rule()],minLevel=50)
        check('Resource minimum satisfied at boundary',allowed())
        save(parent,minLevel=51)
        check('Parent minimum cannot be bypassed by child grant',not allowed())
        me=call(employee,'GET','/api/auth/me').json()
        check('Denied parent and child omitted from navigation',not any(m['id'] in [leaf,parent] for m in me['menus']))
        set_profile(securityLevel=51)
        check('Higher clearance with explicit grants becomes allowed',allowed())
        save(parent,minLevel=0,enabled=False)
        check('Disabled parent denies child',not allowed())
        save(parent,enabled=True)
        save(leaf,rules=[])
        denied=call(employee,'GET','/api/navigation/access/'+leaf)
        check('No grants means default deny',denied.status_code==403)
        result(denied,'DENIED','MENU_ACCESS_DENIED')
        preview=call(admin,'GET','/api/admin/access/preview/employee').json()
        check('Empty top module hidden from preview',not any(m['id'] in [leaf,parent] for m in preview['menus']))
        original=fetch(leaf)
        for bad in [rule('USER','missing-'+prefix),rule('BRANCH',department),rule(low=90,high=10),rule('ALL','anonymous'),rule('POSITION',position,True),rule(low=-1)]:
            r=call(admin,'PUT','/api/admin/access/resources/'+leaf,json={**original,'rules':[bad]})
            check('Malformed or mismatched grant rejected',r.status_code==400)
        check('Invalid updates do not advance version',fetch(leaf)['version']==original['version'])
        saved=save(leaf,rules=[rule('USER','employee',low=40,high=60)],minLevel=0)
        business=next(e for e in events(saved) if e['stage']=='BUSINESS')
        check('Policy business audit captures rule differences',any(c['field']=='rules' and c['after'][0]['subjectId']=='employee' for c in business['changes']))
        stale=call(admin,'PUT','/api/admin/access/resources/'+leaf,json=original)
        check('Stale policy save rejected',stale.status_code==409)
        versions=fetch(leaf)
        # Two competing administrators with the same version: exactly one may save.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(lambda _:call(admin,'PUT','/api/admin/access/resources/'+leaf,json=versions).status_code,range(2)))
        check('Concurrent edits cannot silently overwrite',sorted(replies)==[200,409])
        stale_profile=profile();set_profile(securityLevel=52)
        check('Stale employee access update rejected',call(admin,'PUT','/api/admin/access/users/employee',json=stale_profile).status_code==409)
        save('workflow:start',rules=[])
        check('Function deny enforced on direct business API',call(employee,'POST','/api/workflow/requests',json={'title':prefix+'-denied','description':'test'}).status_code==403)
        save('workflow:start',rules=[rule('USER','employee')])
        save('menu:workflow',enabled=False)
        check('Parent menu revocation also blocks workflow data API',call(employee,'GET','/api/workflow/requests').status_code==403)
        check('Parent menu revocation also blocks workflow write API',call(employee,'POST','/api/workflow/requests',json={'title':prefix+'-denied','description':'test'}).status_code==403)
        check('Denied mutations create no business record',sql('SELECT count(*) FROM business_request WHERE title='+literal(prefix+'-denied'))=='0')
        access_write=fetch('permissions:write')
        check('Last authorization administrator protected',call(admin,'PUT','/api/admin/access/resources/permissions:write',json={**access_write,'rules':[]}).status_code==409)
        # Isolate the recovery invariant even when other test administrators exist.
        save('permissions:write',rules=[rule('USER','admin')])
        admin_profile=profile('admin')
        check('Last administrator role membership protected',call(admin,'PUT','/api/admin/access/users/admin',json={**admin_profile,'roles':[]}).status_code==409)
        check('Administrative recovery retained',call(admin,'GET','/api/admin/access/resources').status_code==200)
        old=fetch(leaf)
        try:
            sql("CREATE FUNCTION access_acceptance_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage='BUSINESS' AND NEW.action='permissions:save' AND NEW.resource_id="+literal(leaf)+" THEN RAISE EXCEPTION 'access acceptance test'; END IF; RETURN NEW; END $$; CREATE TRIGGER access_acceptance_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION access_acceptance_fault()")
            failed=call(admin,'PUT','/api/admin/access/resources/'+leaf,json={**old,'name':prefix+'-rollback','rules':[]})
            check('Audit failure rolls back permission changes',failed.status_code==503 and fetch(leaf)==old)
            result(failed,'FAILURE','AUDIT_UNAVAILABLE')
        finally:sql('DROP TRIGGER IF EXISTS access_acceptance_fault ON audit_event; DROP FUNCTION IF EXISTS access_acceptance_fault()')
    finally:
        for resource,original in snapshots.items():
            current=fetch(resource)
            r=call(admin,'PUT','/api/admin/access/resources/'+resource,json={**original,'version':current['version']})
            if r.status_code!=200:raise RuntimeError('Policy fixture restore failed: '+resource)
        if profile_before is not None:
            current=profile()
            r=call(admin,'PUT','/api/admin/access/users/employee',json={**profile_before,'version':current['version']})
            if r.status_code!=200:raise RuntimeError('Employee fixture restore failed')
        check('Original access policy restored',all(fetch(k)['rules']==v['rules'] for k,v in snapshots.items()))
    print(str(len(checks))+' access checks passed',flush=True)

if __name__=='__main__':
    try:main()
    finally:(ROOT/'docs/verification/access-acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
