"""Explicit version-guarded configuration installation; old OA is never written.

Default: emit reviewable manifest. --apply: audited new releases and menu edits.
Resume only from this installer's receipt; concurrent user changes stop execution.
"""
import json,sys,hashlib,re,html
from pathlib import Path
from copy import deepcopy as cp
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'configurations/research')]
from smoke import login,call
from oa_alignment_20261110 import build,DICT_MODELS,MANAGERS,LEADERS,MEMBERS,ALL
LOCAL=ROOT/'.local/rd-oa-20261110'
BEFORE=json.loads((LOCAL/'current-before.json').read_text('utf-8'))
RECEIPT=LOCAL/'install-receipt.json'
state=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {}
session=None

def save():RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def fp(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def req(method,path,body=None,missing=False):
    r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}))
    r.encoding='utf-8'
    if missing and r.status_code==404:return None
    if r.status_code>=400:raise RuntimeError(f'{method} {path} {r.status_code}: {r.text[:1000]}')
    return r.json() if r.content else None
def grant(resource,roles=None,copy_from=None):
    key='grant:'+resource
    if key in state:return
    old=req('GET','/admin/access/resources/'+resource);r=old['resource']
    src=req('GET','/admin/access/resources/'+copy_from) if copy_from else None
    rules=src['rules'] if src else [dict(subjectType='ROLE',subjectId=role,minLevel=0,maxLevel=100,includeDescendants=False) for role in roles]
    req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=src['resource']['enabled'] if src else r['enabled'],minLevel=src['resource']['minLevel'] if src else r['minLevel'],version=r['version'],rules=rules))
    state[key]=True;save()
def scope(mid,op,roles):
    key='scope:'+mid+':'+op
    if key not in state:state[key]=req('POST',f'/admin/model-security/{mid}/scopes',dict(operation=op,scope='ALL',configuration={}))['resourceId'];save()
    grant(state[key],roles)
def field_right(mid,key,read,write):
    token='field:'+mid+':'+key
    if token not in state:state[token]=req('POST',f'/admin/model-security/{mid}/fields',dict(field=key));save()
    grant(state[token]['read_resource'],read);grant(state[token]['write_resource'],write)
def definition(kind,item,original=None):
    id=item['id'];path='/admin/'+kind+'/'+id;prop='schema' if kind=='models' else 'definition';key=kind+':'+id
    live=req('GET',path,missing=True)
    if live and fp(live[prop])==fp(item[prop]):return live
    expected=state.get(key)
    if live and not ((expected and expected['version']==live['version'] and expected['hash']==fp(live[prop])) or (original and live['version']==original['version'] and fp(live[prop])==fp(original[prop]))):raise RuntimeError('Concurrent edit preserved: '+id)
    body={k:cp(item[k]) for k in ['id','name',prop]}
    if kind=='models':body['description']=item['description']
    if live:out=req('PUT',path,{**body,'version':live['version']})
    else:out=req('POST','/admin/'+kind,{**body,'categoryId':BEFORE['models']['rd_project']['category_id']})
    state[key]=dict(version=out['version'],hash=fp(out[prop]));save();return out
def publish(kind,id,version,expected):
    path='/admin/'+kind+'/'+id;live=req('GET',path);prop='schema' if kind=='models' else 'definition'
    if fp(live[prop])!=fp(expected):raise RuntimeError('Draft changed before publication: '+id)
    if live['published_version']==version:
        assert fp(req('GET',path+'/versions/'+str(version))[prop])==fp(expected);return
    if live['published_version']!=version-1:raise RuntimeError('Unexpected released version: '+id)
    out=req('POST',path+'/publish',dict(version=live['version']))
    state[kind+':'+id]=dict(version=out['version'],hash=fp(out[prop]));save()
    print('Published',id,'V'+str(version),flush=True)
def new_menu(key,name,page,parent,order,icon,copy_from,roles=None):
    token='menu:'+key
    if token not in state:
        existing=req('GET','/admin/menus')
        if page and any(m.get('pageKey')==page for m in existing):raise RuntimeError('Existing unreviewed route '+page)
        out=req('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=order,enabled=True,minLevel=0,description='研发配置 · 旧 OA 业务字段对齐'))
        state[token]=out['id'];save()
    grant(state[token],roles,copy_from if not roles else None);return state[token]
def edit_menu(old,**patch):
    token='menu-edit:'+old['id']
    if state.get(token):return
    live=next(m for m in req('GET','/admin/menus') if m['id']==old['id'])
    if live['version']!=old['version']:raise RuntimeError('Menu concurrently edited: '+old['name'])
    body={k:live.get(k) for k in ['name','kind','parentId','pageKey','sortOrder','enabled','minLevel','description','icon','version','displayArea']}
    body.update(patch);req('PUT','/admin/menus/'+old['id'],body);state[token]=True;save()
def menus():
    rows=BEFORE['menus'];root=next(m['id'] for m in rows if m['name']=='研发管理' and not m['parentId'])
    bypage={m['pageKey']:m for m in rows if m.get('pageKey')}
    groups={}
    for key,name,order,icon in [('project','项目管理',10,'chip'),('execution','任务执行',20,'clipboardCheck'),('material','资料与变更',30,'folderOpen'),('basis','基础配置',50,'settings')]:
        groups[key]=new_menu('group_'+key,name,None,root,order,icon,root)
    points=bypage['model-view:rd_score:main'];edit_menu(points,name='积分管理',pageKey=None,sortOrder=40);groups['points']=points['id']
    assignments={
        'project':['model:rd_project','model-view:rd_project:board','model:rd_request','model-view:rd_project:customer','model-view:rd_project:review','model:rd_validation'],
        'execution':['model-view:rd_task:mine','model:rd_task','model-view:rd_task:board','model-view:rd_task:schedule','model-view:rd_task:acceptance','model:rd_hours'],
        'material':['model:rd_delivery','model:rd_change'],
        'points':['model:rd_score','model-view:rd_task:scoring'],
        'basis':['model:rd_score_rule'],
    }
    for group,pages in assignments.items():
        for index,page in enumerate(pages):edit_menu(bypage[page],parentId=groups[group],sortOrder=(index+1)*10)
    new_menu('my_hours','我的工时','model-view:rd_hours:mine',groups['execution'],70,'clock',bypage['model:rd_hours']['id'])
    new_menu('my_score','我的积分','model-view:rd_score:mine',groups['points'],15,'award',bypage['model:rd_score']['id'])
    new_menu('solution','方案资料库','model:rd_solution',groups['material'],5,'folderOpen',root,ALL)
    for index,(mid,name) in enumerate(DICT_MODELS.items()):new_menu(mid,name,'model:'+mid,groups['basis'],(index+2)*10,'settings',root,ALL)
    # Existing global-project route stays last with its restrictive grants.
    for key,page in [('project','model:rd_project'),('task','model:rd_task'),('request','model:rd_request'),('score','model:rd_score'),('hours','model:rd_hours')]:state['route:'+key]=bypage[page]['id']
    save()
def dictionaries():
    """Import only formal configuration vocabularies, never project/task/sales rows."""
    for mid,cid,column in [('rd_power','171','xmmc'),('rd_protocol','294','mc'),('rd_product_line','780','cpmc'),('rd_solution_family','292','mc')]:
        grouped={}
        for row in json.loads((LOCAL/f'dictionary-{cid}.json').read_text('utf-8')):
            label=html.unescape(re.sub('<[^>]*>','',str(row[column]))).strip()
            if label:grouped.setdefault(label,[]).append(str(row['id']))
        for label,ids in grouped.items():
            token='dictionary:'+mid+':'+fp(label)[:20]
            if token in state:continue
            data=dict(title=label,source_key='oa:'+cid+':'+','.join(ids),status='启用',description='旧 OA 基础配置原值；同名项合并，源 ID 保留。')
            import uuid
            rid=str(uuid.uuid5(uuid.NAMESPACE_URL,'xhc:rd:oa:20261110:'+token))
            out=req('POST',f'/models/{mid}/records',dict(schemaVersion=1,requestId=rid,data=data))
            state[token]=out['id'];save()
    print('Formal dictionary values imported; no project/task/sales history copied.',flush=True)
def portals(manifest):
    snap=LOCAL/'portals-before.json'
    if not snap.exists():
        data={p['id']:req('GET','/admin/portals/'+p['id']) for p in BEFORE['portals']['items'] if p['name'] in ['研发门户','CEO驾驶舱']}
        snap.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
    snapshots=json.loads(snap.read_text('utf-8'))
    for id,old in snapshots.items():
        token='portal:'+id
        if state.get(token)=='PUBLISHED':continue
        config=cp(old['configuration'])
        def update(value):
            if isinstance(value,dict):
                if value.get('pageId')=='history':return
                if value.get('sourceType')=='model' and value.get('sourceId') in manifest['versions']:
                    value['schemaVersion']=manifest['versions'][value['sourceId']]
                for v in value.values():update(v)
            elif isinstance(value,list):
                for v in value:update(v)
        update(config)
        if old['configuration']['name']=='研发门户':
            for widget in config['widgets']:
                if widget['id']=='rd_quick':
                    widget['menuIds']=[state['route:'+k] for k in ['request','project','task','hours','score']]+[state['menu:solution']]
                    widget['appearance']['menuIcons']={k:v for k,v in widget['appearance'].get('menuIcons',{}).items() if k in widget['menuIds']}
            # Preserves current page structure, audiences, styles and financial pending state.
            page='delivery' if any(p['id']=='delivery' for p in config['pages']) else config['pages'][0]['id']
            config['widgets'].append(dict(id='rd_solution_library',type='records',title='方案复用与资料沉淀',pageId=page,span=12,sourceId='rd_solution',mobileVisible=True,desktopVisible=True,mobileOrder=0,height=0,appearance=dict(icon='folderOpen',accent='#3567bd',emphasis='standard')))
        live=req('GET','/admin/portals/'+id)
        if state.get(token)!='DRAFT':
            if live['version']!=old['version'] or fp(live['configuration'])!=fp(old['configuration']):raise RuntimeError('Portal concurrently edited: '+old['configuration']['name'])
            live=req('PUT','/admin/portals/'+id,dict(version=live['version'],configuration=config));state[token]='DRAFT';state[token+':version']=live['version'];state[token+':hash']=fp(live['configuration']);save()
        if live['version']!=state[token+':version'] or fp(live['configuration'])!=state[token+':hash']:raise RuntimeError('Portal changed after reviewed draft')
        req('POST','/admin/portals/'+id+'/publish',dict(version=live['version']));state[token]='PUBLISHED';save()
        print('Published portal',old['configuration']['name'],flush=True)
def main():
    global session
    manifest=build(BEFORE)
    (ROOT/'configurations/research/oa-alignment-20261110.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared',len(manifest['models']),'model configurations');return
    session=login('admin')
    # Data-link sources must exist as published metadata before dependent drafts.
    for item in manifest['models']:
        if item['id'] in manifest['newModels']:
            definition('models',item);publish('models',item['id'],1,item['schema'])
    for item in manifest['models']:
        if item['id'] not in manifest['newModels']:definition('models',item,BEFORE['models'].get(item['id']))
    order=[*DICT_MODELS,'rd_solution','rd_score_rule','rd_project','rd_task','rd_request','rd_hours','rd_delivery','rd_change','rd_score','rd_validation','rd_revenue','rd_labor_cost','rd_attendance']
    byid={m['id']:m for m in manifest['models']}
    for mid in order:publish('models',mid,manifest['versions'][mid],byid[mid]['schema'])
    for item in manifest['actions']:
        path='/admin/business-actions/'+item['id']
        existing=req('GET',f'/admin/business-actions?modelId={item["modelId"]}&modelVersion={item["modelVersion"]}')
        live=next((x for x in existing if x['id']==item['id']),None)
        if live and fp(live['definition'])!=fp(item['definition']):raise RuntimeError('Action concurrently edited: '+item['id'])
        if not live:live=req('POST','/admin/business-actions',{k:item[k] for k in ['id','name','modelId','modelVersion','definition']})
        if not live['published_version']:req('POST',path+'/publish',dict(version=live['version']))
        grant('action:'+item['id']+':execute',copy_from=item['copyPermission'])
    for item in manifest['flows']:
        definition('flow-designs',item,BEFORE['flows'][item['id']]);publish('flow-designs',item['id'],BEFORE['flows'][item['id']]['published_version']+1,item['definition'])
    for mid in manifest['newModels']:
        grant('model:'+mid+':read',ALL)
        for op in ['create','edit','delete']:grant('model:'+mid+':'+op,MANAGERS)
        scope(mid,'read',ALL);scope(mid,'edit',MANAGERS)
    field_right('rd_solution','internal_package',MEMBERS+['RD_EXECUTIVE'],MANAGERS)
    menus();dictionaries();portals(manifest)
    state['status']='INSTALLED';state['manifestFingerprint']=fp(manifest);save()
    print('R&D configuration installed; external integration and historic business migration not performed.',flush=True)
if __name__=='__main__':main()
