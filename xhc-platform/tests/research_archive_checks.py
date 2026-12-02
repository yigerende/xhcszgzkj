"""HTTP checks for model-owned navigation and archive-only R&D creation."""
import json,uuid
from copy import deepcopy as cp
from smoke import call,ROOT
from research_test_identity import employee_identity

def verify_navigation(a,req,check):
    before=json.loads((ROOT/'.local/model-view-tabs-20261110/before.json').read_text('utf8'))
    for mid in before['models']:
        old=before['models'][mid]
        check('Historical model preserved '+mid,req('GET',f'/admin/models/{mid}/versions/{old["published_version"]}')['schema']==old['schema'])
        definition=req('GET',f'/models/{mid}/workspaces/main')
        check('Model owns navigation '+mid,definition['schema']['workspace']['navigationMode']=='MODEL')
    menus=req('GET','/admin/menus')
    check('Duplicate left-side views hidden',all(m['displayArea']=='HIDDEN' for m in menus if (m.get('pageKey') or '').startswith('model-view:rd_')))
    flow=req('GET','/admin/flow-designs/rd_initiation');d=flow['definition']
    check('Only archive has creation hook',not any(n.get('hooks',{}).get('after') for n in [d['application'],*d['nodes']]) and len(d['archive']['hooks']['after'])==1)
    check('Old workflow version unchanged',req('GET','/admin/flow-designs/rd_initiation/versions/'+str(before['flow']['published_version']))['definition']==before['flow']['definition'])
    with employee_identity(a,['EMPLOYEE','RD_MEMBER']) as (uid,employee):
        definition=req('GET','/models/rd_project/workspaces/main',s=employee)
        check('Restricted global/review tabs excluded',not {'global','review'}&{v['id'] for v in definition['schema']['workspace']['views']})
        for suffix in ['', '/records','/metrics','/tabs']:
            check('Restricted global endpoint '+suffix,call(employee,'GET','/api/models/rd_project/workspaces/global'+suffix).status_code==403)
        nav=req('GET','/admin/models/rd_project/view-navigation');original=cp(nav['configuration']);cfg=cp(original)
        tid='verify_'+uuid.uuid4().hex[:10];resource='model-view:rd_project:'+tid+':read'
        cfg['views'].append(dict(id=tid,name='Temporary acceptance view',type='LIST',columns=['title'],accessMode='RESTRICTED',enabled=True))
        try:
            current=req('PUT','/admin/models/rd_project/view-navigation',dict(version=nav['version'],configuration=cfg))
            check('Stale navigation update rejected',call(a,'PUT','/api/admin/models/rd_project/view-navigation',json=dict(version=nav['version'],configuration=cfg)).status_code==409)
            check('Restricted tab defaults deny',call(employee,'GET','/api/models/rd_project/workspaces/'+tid).status_code==403)
            g=req('GET','/admin/access/resources/'+resource);r=g['resource']
            req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=True,minLevel=r['minLevel'],version=r['version'],rules=g['rules']+[dict(subjectType='USER',subjectId=uid,minLevel=0,maxLevel=100,includeDescendants=False)]))
            check('Tab available without a corresponding menu',req('GET','/models/rd_project/workspaces/'+tid,s=employee)['view']['id']==tid and not any(m.get('pageKey')=='model-view:rd_project:'+tid for m in menus))
            check('Tab save preserves model and flow releases',req('GET','/admin/models/rd_project')['published_version']==5 and req('GET','/admin/flow-designs/rd_initiation')['published_version']==flow['published_version'])
            cfg['views'][-1]['enabled']=False
            current=req('PUT','/admin/models/rd_project/view-navigation',dict(version=current['version'],configuration=cfg))
            for suffix in ['', '/records','/metrics','/tabs']:check('Disabled view denied '+suffix,call(employee,'GET','/api/models/rd_project/workspaces/'+tid+suffix).status_code==404)
            cfg['views'][-1]['enabled']=True
            current=req('PUT','/admin/models/rd_project/view-navigation',dict(version=current['version'],configuration=cfg))
            g=req('GET','/admin/access/resources/'+resource);r=g['resource']
            req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=True,minLevel=r['minLevel'],version=r['version'],rules=[x for x in g['rules'] if x['subjectId']!=uid]))
            check('Revoked grant applies immediately',call(employee,'GET','/api/models/rd_project/workspaces/'+tid+'/records').status_code==403)
        finally:
            current=req('GET','/admin/models/rd_project/view-navigation')
            req('PUT','/admin/models/rd_project/view-navigation',dict(version=current['version'],configuration=original))
            g=req('GET','/admin/access/resources/'+resource);r=g['resource']
            req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=False,minLevel=r['minLevel'],version=r['version'],rules=[]))

def verify_gate(a,application,data,req,check,fixtures):
    for mid in ['rd_project','rd_task']:
        definition=req('GET','/models/'+mid+'/workspaces/main')
        check('Direct create not advertised '+mid,definition['canCreate'] is False)
        r=call(a,'POST','/api/models/'+mid+'/records',json=dict(schemaVersion=definition['version'],draft=True,requestId=str(uuid.uuid4()),data={}))
        if r.status_code==200:fixtures.register('records',r.json()['id'])
        check('Direct even draft creation blocked '+mid,r.status_code in [400,403])
        r=call(a,'POST','/api/models/'+mid+'/records',json=dict(schemaVersion=definition['version']-1,draft=True,requestId=str(uuid.uuid4()),data={}))
        check('Old version creation cannot bypass '+mid,r.status_code==409)
    check('New project opens initiation',req('GET','/models/rd_project/workspaces/main')['schema']['workspace']['createWorkflow']=='rd_initiation')
    bundle=req('GET','/admin/flow-designs/rd_initiation')['definition']['archive']['hooks']['after'][0]
    r=call(a,'POST',f'/api/models/rd_request/records/{application["id"]}/actions/{bundle["id"]}',json=dict(actionVersion=1,recordVersion=application['version'],requestId=str(uuid.uuid4())))
    check('Cannot manually invoke archive creation',r.status_code==400)
    for label,rows in [('duplicate',[data['selected_tasks'][0]]*2),('empty',[])]:
        invalid={**data,'title':data['title']+label,'selected_tasks':rows}
        r=call(a,'POST','/api/models/rd_request/records',json=dict(schemaVersion=5,requestId=str(uuid.uuid4()),data=invalid))
        if r.status_code==200:fixtures.register('records',r.json()['id'])
        check('Selection rejects '+label,r.status_code==400)

def verify_outcomes(a,data,req,check,fixtures):
    # Use current active admin identity for subsequent exact-ID test scenarios.
    data=cp(data)
    for row in data['selected_tasks']:row['assignee']=dict(id='admin',label='admin')
    def create_start(label,invalid=False):
        payload=cp(data);payload['title']='RDARCHIVE-'+uuid.uuid4().hex[:8]+label
        if invalid:payload['selected_tasks'][1]['plan_end']='2026-11-01'
        app=req('POST','/models/rd_request/records',dict(schemaVersion=5,requestId=str(uuid.uuid4()),data=payload));fixtures.register('records',app['id'])
        run=req('POST','/flows/runs',dict(workflowId='rd_initiation',workflowVersion=7,recordId=app['id'],recordVersion=app['version'],requestId=str(uuid.uuid4())));fixtures.register('runs',run['id'])
        return app,req('GET','/flows/runs/'+run['id'])
    def decision(run,choice='APPROVE',patch=None):return dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision=choice,comment='Isolated archive acceptance',patch=patch or {})
    def projects(app):
        result=req('GET','/models/rd_project/workspaces/main/records?q='+app['data']['title'])['items']
        for p in result:
            fixtures.register('records',p['id'])
            for t in req('GET','/models/rd_project/records/'+p['id']+'/relations/tasks')['items']:fixtures.register('records',t['id'])
        return result
    app,run=create_start('Rejected')
    req('POST','/flows/runs/'+run['id']+'/decision',decision(run,'REJECT'))
    check('Rejected application generates nothing',not projects(app))
    app,run=create_start('Withdrawn')
    req('POST','/flows/runs/'+run['id']+'/withdraw',dict(version=run['version'],recordVersion=run['recordVersion'],reason='Isolated archive acceptance'))
    check('Withdrawn application generates nothing',not projects(app))
    app,run=create_start('Rollback',True)
    r=call(a,'POST','/api/flows/runs/'+run['id']+'/decision',json=decision(run))
    check('Invalid child task aborts archive',r.status_code==400)
    check('Failed archive leaves no partial project',not projects(app) and req('GET','/flows/runs/'+run['id'])['status']=='PENDING')
    req('POST','/flows/runs/'+run['id']+'/decision',decision(run,patch={'selected_tasks':data['selected_tasks'][:1]}))
    result=projects(app)
    check('Final approved selection determines generated count',len(result)==1 and req('GET','/models/rd_project/records/'+result[0]['id']+'/relations/tasks')['total']==1)
    task=req('GET','/models/rd_project/records/'+result[0]['id']+'/relations/tasks')['items'][0]
    for mid,rid in [('rd_project',result[0]['id']),('rd_task',task['id'])]:
        record=req('GET',f'/models/{mid}/records/{rid}')
        r=call(a,'POST',f'/api/models/{mid}/records',json=dict(schemaVersion=record['schema_version'],requestId=str(uuid.uuid4()),data=record['data']))
        if r.status_code==200:fixtures.register('records',r.json()['id'])
        check('Valid complete payload still cannot bypass '+mid,r.status_code==403)
