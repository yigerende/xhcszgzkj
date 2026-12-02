"""Reviewed, resumable API configuration. No old OA or business record writes."""
import json,sys,hashlib
from pathlib import Path
from copy import deepcopy as cp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
sys.stdout.reconfigure(encoding='utf-8')
LOCAL=ROOT/'.local/model-view-tabs-20261110'
BEFORE=json.loads((LOCAL/'before.json').read_text('utf8'))
RECEIPT=LOCAL/'install-receipt.json'
state=json.loads(RECEIPT.read_text('utf8')) if RECEIPT.exists() else {}
session=None
def save():RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf8')
def fp(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def req(method,path,body=None):
    r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}));r.encoding='utf8'
    if r.status_code>=400:raise RuntimeError(f'{method} {path} {r.status_code}: {r.text[:1100]}')
    return r.json() if r.content else None
def grant(resource,source):
    key='grant:'+resource
    if state.get(key):return
    old=req('GET','/admin/access/resources/'+resource)['resource']
    req('PUT','/admin/access/resources/'+resource,dict(name=old['name'],version=old['version'],enabled=source['resource']['enabled'],minLevel=source['resource']['minLevel'],rules=source['rules']))
    state[key]=True;save()
def publish(kind,item,original,version):
    id=item['id'];key=kind+':'+id;path='/admin/'+kind+'/'+id;prop='schema' if kind=='models' else 'definition'
    live=req('GET',path)
    if state.get(key)=='PUBLISHED':
        assert fp(live[prop])==fp(item[prop]) and live['published_version']==version,'Concurrent change '+id
        return
    if not state.get(key):
        assert live['version']==original['version'] and fp(live[prop])==fp(original[prop]),'Concurrent edit '+id
        body={k:cp(item[k]) for k in ['name',prop]}
        if kind=='models':body['description']=item['description']
        live=req('PUT',path,{**body,'version':live['version']});state[key]='DRAFT';state[key+':version']=live['version'];save()
    assert live['version']==state[key+':version'] and fp(live[prop])==fp(item[prop])
    req('POST',path+'/publish',dict(version=live['version']));state[key]='PUBLISHED';save();print('Published',id,'V'+str(version),flush=True)
def build():
    mids=['rd_request','rd_project','rd_task','rd_score','rd_validation']
    models={mid:cp(BEFORE['models'][mid]) for mid in mids};versions={mid:m['published_version']+1 for mid,m in models.items()}
    aids={a['id']:a['id']+'_a7' for mid in mids for a in BEFORE['actions'][mid]}
    assert all(len(a)<=40 for a in aids.values())
    bundle=aids[BEFORE['actions']['rd_request'][0]['id']]
    def replace(v):
        if isinstance(v,dict):return {k:replace(x) for k,x in v.items()}
        if isinstance(v,list):return [replace(x) for x in v]
        if isinstance(v,str):
            for old,new in aids.items():
                if v=='action:'+old+':execute':return 'action:'+new+':execute'
        return v
    for mid,m in models.items():
        m['schema']=replace(m['schema'])
        for source in m['schema'].get('recordSources',[]):
            if source.get('modelId') in versions:source['version']=versions[source['modelId']]
    for mid in ['rd_request','rd_project']:
        models[mid]['schema']['workspace'].update(createWorkflow='rd_initiation',createLabel='发起项目立项')
    field=next(f for f in models['rd_request']['schema']['fields'] if f['key']=='selected_tasks')
    field['label']='科研任务（多选）';field['required']=True
    field['config'].update(selectionField='task_type',selectionTitle='name')
    for mid in ['rd_project','rd_task']:
        models[mid]['schema'].setdefault('constraints',[]).append(dict(type='CREATION_ACTION',actions=[bundle],hookOnly=True,message='项目及科研任务必须由项目立项申请归档后生成，不允许直接新建。'))
    project=models['rd_project']['schema']
    models['rd_request']['schema']['serialization']=dict(group='rd_scoring',field='title')
    project['serialization']=dict(group='rd_scoring',field='request')
    next(f for f in project['fields'] if f['key']=='request')['required']=True
    project['constraints'] += [dict(type='REFERENCE_GUARD',reference='request',approved=True,message='立项申请归档前不能创建研发项目。')]
    actions=[]
    for mid in mids:
        for old in BEFORE['actions'][mid]:
            definition=cp(old['definition'])
            if mid=='rd_request':definition['oncePerRecord']=True
            for step in definition.get('steps',[]):
                if step.get('targetModel') in versions:step['targetVersion']=versions[step['targetModel']]
            actions.append(dict(id=aids[old['id']],name='立项归档 · 创建项目与选定科研任务' if mid=='rd_request' else old['name'],modelId=mid,modelVersion=versions[mid],definition=definition,copyPermission='action:'+old['id']+':execute'))
    flow=cp(BEFORE['flow']);d=flow['definition'];d['modelVersion']=versions['rd_request']
    for node in [d['application'],*d['nodes'],d['archive']]:
        for phase,bindings in node.get('hooks',{}).items():node['hooks'][phase]=[h for h in bindings if h['id'] not in aids]
    d['archive'].setdefault('hooks',{}).setdefault('after',[]).append(dict(id=bundle,version=1))
    return dict(models=list(models.values()),versions=versions,actions=actions,flow=flow,bundle=bundle)
def navigation():
    menus={m['id']:m for m in BEFORE['menus']};pages={m['pageKey']:m for m in menus.values() if m.get('pageKey')}
    for mid,m in BEFORE['models'].items():
        token='navigation:'+mid
        if state.get(token):continue
        views=cp(m['schema']['workspace']['views'])
        for v in views:v.update(enabled=True,accessMode='RESTRICTED')
        cfg=dict(mode='MODEL',showTabs=True,showCounts=False,views=views)
        old=req('GET','/admin/models/'+mid+'/view-navigation');assert old['version']==0,'Unreviewed navigation '+mid
        req('PUT','/admin/models/'+mid+'/view-navigation',dict(version=0,configuration=cfg))
        for v in views:
            menu=pages.get('model-view:'+mid+':'+v['id']) or pages['model:'+mid]
            chain=[];p=menu
            while p:
                g=BEFORE['grants'][p['id']];chain.append(g);p=menus.get(p.get('parentId'))
            # This install's original grants are role-only. Preserve ancestor intersections.
            for g in chain:
                assert all(r['subjectType']=='ROLE' and r['minLevel']==0 and r['maxLevel']==100 for r in g['rules'])
            roles=set.intersection(*[{r['subjectId'] for r in g['rules']} for g in chain])
            source=cp(chain[0]);source['rules']=[r for r in source['rules'] if r['subjectId'] in roles]
            source['resource'].update(enabled=all(g['resource']['enabled'] for g in chain),minLevel=max(g['resource']['minLevel'] for g in chain))
            grant('model-view:'+mid+':'+v['id']+':read',source)
        state[token]=True;save()
    for old in BEFORE['menus']:
        page=old.get('pageKey') or ''
        if not page.startswith('model-view:rd_'):continue
        token='menu:'+old['id']
        if state.get(token):continue
        live=next(m for m in req('GET','/admin/menus') if m['id']==old['id']);assert live['version']==old['version']
        body={k:live.get(k) for k in ['name','kind','parentId','pageKey','sortOrder','enabled','minLevel','description','icon','version','displayArea']}
        if page=='model-view:rd_project:global':body.update(pageKey=None,name='经营数据来源')
        else:body['displayArea']='HIDDEN'
        req('PUT','/admin/menus/'+old['id'],body);state[token]=True;save()
def portals(versions):
    for pid,old in BEFORE['portals'].items():
        token='portal:'+pid
        if state.get(token)=='PUBLISHED':continue
        cfg=cp(old['configuration'])
        def update(v):
            if isinstance(v,dict):
                if v.get('pageId')=='history':return
                if v.get('sourceType')=='model' and v.get('sourceId') in versions:v['schemaVersion']=versions[v['sourceId']]
                for x in v.values():update(x)
            elif isinstance(v,list):
                for x in v:update(x)
        update(cfg);live=req('GET','/admin/portals/'+pid)
        if not state.get(token):
            assert live['version']==old['version'] and fp(live['configuration'])==fp(old['configuration']),'Portal concurrently edited'
            live=req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=cfg));state[token]='DRAFT';state[token+':version']=live['version'];save()
        assert live['version']==state[token+':version'] and fp(live['configuration'])==fp(cfg)
        req('POST','/admin/portals/'+pid+'/publish',dict(version=live['version']));state[token]='PUBLISHED';save()
def main():
    global session
    manifest=build();(ROOT/'configurations/research/archive-and-tabs-20261110.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    if '--apply' not in sys.argv:print('Prepared',manifest['versions']);return
    assert json.loads((LOCAL/'backup-verified.json').read_text())['restoreListVerified']
    session=login('admin')
    for m in manifest['models']:publish('models',m,BEFORE['models'][m['id']],manifest['versions'][m['id']])
    for a in manifest['actions']:
        token='action:'+a['id']
        if not state.get(token):
            out=req('POST','/admin/business-actions',{k:v for k,v in a.items() if k!='copyPermission'});state[token]=out['version'];save()
        if state[token]!='PUBLISHED':
            req('POST','/admin/business-actions/'+a['id']+'/publish',dict(version=state[token]));state[token]='PUBLISHED';save()
        grant('action:'+a['id']+':execute',req('GET','/admin/access/resources/'+a['copyPermission']))
    publish('flow-designs',manifest['flow'],BEFORE['flow'],BEFORE['flow']['published_version']+1)
    navigation();portals(manifest['versions']);state['status']='INSTALLED';save();print('INSTALLED',flush=True)
if __name__=='__main__':main()
