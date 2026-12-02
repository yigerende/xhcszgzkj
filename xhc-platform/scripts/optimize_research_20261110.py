"""Explicit, resumable, optimistic R&D configuration upgrade through audited APIs.

Run without arguments to write the reviewable configuration only. --apply installs.
The frozen before snapshot is never overwritten; current edits cause a conflict.
"""
import json,sys,hashlib
from pathlib import Path
from copy import deepcopy as cp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
sys.path.insert(0,str(ROOT/'configurations/research'))
from smoke import login,call
from optimize_20261110 import build,MANAGERS,LEADERS,MEMBERS,ALL
LOCAL=ROOT/'.local/research-optimization-20261110'
BEFORE=json.loads((LOCAL/'before.json').read_text('utf-8'))
MANIFEST=ROOT/'configurations/research/optimization-20261110.json'
RECEIPT=LOCAL/'receipt.json'
state=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {}
a=None
def fp(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def persist():RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def req(method,path,body=None,missing=False):
    r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
    if missing and r.status_code==404:return None
    if r.status_code>=400:raise RuntimeError(f'{method} {path} {r.status_code}: {r.text[:900]}')
    return r.json() if r.content else None
def role(r):return dict(subjectType='ROLE',subjectId=r,minLevel=0,maxLevel=100,includeDescendants=False)
def grant(resource,roles=None,copy_from=None):
    key='grant:'+resource
    if state.get(key):return
    old=req('GET','/admin/access/resources/'+resource);r=old['resource']
    if copy_from:
        source=req('GET','/admin/access/resources/'+copy_from);rules=source['rules'];enabled=source['resource']['enabled'];level=source['resource']['minLevel']
    else:rules=[role(x) for x in roles];enabled=r['enabled'];level=r['minLevel']
    req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=enabled,minLevel=level,version=r['version'],rules=rules))
    state[key]=True;persist()
def scope(mid,op,kind,roles,config=None):
    key='scope:'+mid+':'+op+':'+kind+':'+fp(config or {})[:8]
    if key not in state:
        x=req('POST',f'/admin/model-security/{mid}/scopes',dict(operation=op,scope=kind,configuration=config or {}));state[key]=x['resourceId'];persist()
    grant(state[key],roles)
def field_grant(mid,key,roles):
    token='field:'+mid+':'+key
    if token not in state:
        r=req('POST',f'/admin/model-security/{mid}/fields',{'field':key});state[token]=r;persist()
    grant(state[token]['write_resource'],roles)
    grant(state[token]['read_resource'],ALL)
def save_definition(kind,item,original=None):
    id=item['id'];key=kind+':'+id;prop='schema' if kind=='models' else 'definition';path='/admin/'+kind+'/'+id
    old=req('GET',path,missing=True)
    if old and fp(old[prop])==fp(item[prop]):
        state[key]={'version':old['version'],'fingerprint':fp(old[prop])};persist();return old
    expected=state.get(key)
    if old and not ((expected and expected['version']==old['version'] and expected['fingerprint']==fp(old[prop])) or (original and original['version']==old['version'] and fp(original[prop])==fp(old[prop]))):
        raise RuntimeError('Concurrent/unreviewed change preserved: '+id)
    body={k:cp(item[k]) for k in ['id','name',prop]}
    if kind=='models':body['description']=item['description']
    if old:old=req('PUT',path,{**body,'version':old['version']})
    else:old=req('POST','/admin/'+kind,{**body,'categoryId':BEFORE['models']['rd_project']['category_id'] if kind=='models' else BEFORE['flows']['rd_initiation']['category_id']})
    state[key]={'version':old['version'],'fingerprint':fp(old[prop])};persist();return old
def publish(kind,id,expected):
    path='/admin/'+kind+'/'+id;old=req('GET',path)
    if old['published_version']==expected:
        release=req('GET',path+'/versions/'+str(expected));prop='schema' if kind=='models' else 'definition'
        if fp(release[prop])!=fp(old[prop]):raise RuntimeError('Released configuration differs: '+id)
        return
    if old['published_version']!=expected-1:raise RuntimeError('Release changed: '+id)
    old=req('POST',path+'/publish',{'version':old['version']});state[kind+':'+id]['version']=old['version'];persist()
    print('Published',id,old['published_version'],flush=True)
def menu(key,name,page,parent,order,roles,icon):
    token='menu:'+key
    if token not in state:
        rows=req('GET','/admin/menus');old=next((x for x in rows if page and x['pageKey']==page),None)
        if old:raise RuntimeError('Existing menu not in receipt; review: '+page)
        old=req('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=order,enabled=True,minLevel=0,description='研发优化 · 后台配置应用'))
        state[token]=old['id'];persist()
    grant(state[token],roles);return state[token]
def polish_menus():
    """Only R&D menu icons; preserve names, order, permissions and user edits."""
    icons={'model:rd_project':'chip','model-view:rd_project:board':'grid','model-view:rd_task:mine':'users','model:rd_task':'clipboardCheck','model-view:rd_task:board':'grid','model-view:rd_task:schedule':'calendar','model:rd_request':'form','model:rd_hours':'clock','model:rd_delivery':'folderOpen','model:rd_change':'shield','model-view:rd_project:global':'chart'}
    old_by_id={x['id']:x for x in BEFORE['menus']}
    for current in req('GET','/admin/menus'):
        old=old_by_id.get(current['id']);icon=icons.get(current.get('pageKey'))
        if not old or not icon or current['icon']!=old['icon'] or current['icon']==icon:continue
        body={k:current[k] for k in ['name','kind','parentId','pageKey','sortOrder','enabled','minLevel','description','version']}
        body['icon']=icon
        req('PUT','/admin/menus/'+current['id'],body)
        state['icon:'+current['id']]=icon;persist()
def portal(manifest):
    if state.get('portalPublished'):return
    old=BEFORE['researchPortal'];id=old['id'];live=req('GET','/admin/portals/'+id)
    if 'portalDraft' not in state:
        if live['version']!=old['version'] or fp(live['configuration'])!=fp(old['configuration']):raise RuntimeError('Research portal changed concurrently; preserve and review')
        c=cp(old['configuration']);c['pages'].append(dict(id='history',title='历史配置统计'))
        c['banner']['subtitle']='电源方案研发：任务交付、投入工时、难度积分与客户采用全程可追溯。'
        for w in c['widgets']:
            if w['id'] in ['rd_kpi','rd_project_trend','rd_task_mix']:
                w['pageId']='history';w['title']='历史 · '+w['title']
                w['appearance']['caption']='保留原发布版本统计，未迁移旧单据；新配置数据见其他页签。'
        def measure(id,label,mid,field='',agg='count',unit='项'):
            return dict(id=id,label=label,domain='research',sourceType='model',sourceId=mid,schemaVersion=manifest['versions'][mid],aggregation=agg,valueField=field,timeMode='snapshot',dateField='@created',unit=unit,precision=2 if field else 0,description='本轮新配置版本的授权记录；旧单据保留在历史配置统计。')
        def widget(id,type,title,page,span=6,**kw):
            return dict(id=id,type=type,title=title,span=span,pageId=page,mobileVisible=True,desktopVisible=True,mobileOrder=0,height=390 if type in ['ranking','composition'] else 0,appearance=dict(icon='chart',accent='#3567bd',emphasis='standard'),**kw)
        c['widgets'].insert(0,widget('rd_current','kpi','当前配置 · 研发执行', 'main',12,analysis=dict(metrics=[measure('projects','项目数','rd_project'),measure('tasks','任务数','rd_task'),measure('hours','登记工时（含待确认）','rd_hours','hours','sum','h')])))
        c['widgets'] += [widget('rd_type_mix','composition','项目类型分布','insight',6,analysis=dict(chart='donut',dimension='work_type',metrics=[measure('p','项目数','rd_project')])),widget('rd_outcome_mix','composition','客户采用阶段','insight',6,analysis=dict(chart='bar',dimension='commercial_stage',metrics=[measure('p','项目数','rd_project')])),widget('rd_person_hours','ranking','人员投入工时（含待确认）','insight',6,analysis=dict(chart='bar',dimension='person',metrics=[measure('h','登记工时','rd_hours','hours','sum','h')])),widget('rd_hour_mix','composition','投入性质分布（含待确认）','insight',6,analysis=dict(chart='donut',dimension='work_kind',metrics=[measure('h','登记工时','rd_hours','hours','sum','h')])),widget('rd_score_records','records','积分分配与复核','business',6,sourceId='rd_score'),widget('rd_customer_records','records','客户验证跟进','business',6,sourceId='rd_validation')]
        for w in c['widgets']:
            if w['id']=='rd_quick':w['menuIds'] += [state['menu:score'],state['menu:validation']]
            if w['id']=='rd_notes':w['blocks']=[dict(type='paragraph',text='标准积分按项目类型、功率段、协议和研发步骤定标；任务验收后按贡献分配，经理复核生效。'),dict(type='paragraph',text='确认积分和确认工时在项目、任务详情中汇总；门户登记工时含待确认，不冒充绩效结论。')]
        saved=req('PUT','/admin/portals/'+id,dict(version=live['version'],configuration=c));state['portalDraft']=saved;persist()
    saved=state['portalDraft'];live=req('GET','/admin/portals/'+id)
    if live['version']!=saved['version']:raise RuntimeError('Portal changed after draft; review before publication')
    out=req('POST','/admin/portals/'+id+'/publish',{'version':live['version']});state['portalPublished']=out;persist()
    print('Published research portal',flush=True)
def main():
    global a
    m=build(BEFORE);MANIFEST.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared',MANIFEST);return
    a=login('admin')
    # Persist all drafts before cross-model publication.
    for item in m['models']:save_definition('models',item,BEFORE['models'].get(item['id']))
    order=['rd_score_rule','rd_project','rd_task','rd_request','rd_hours','rd_delivery','rd_change','rd_score','rd_validation']
    for mid in order:publish('models',mid,m['versions'][mid])
    for item in m['actions']:
        token='action:'+item['id'];path='/admin/business-actions/'+item['id']
        rows=req('GET',f'/admin/business-actions?modelId={item["modelId"]}&modelVersion={item["modelVersion"]}')
        old=next((x for x in rows if x['id']==item['id']),None)
        if old and fp(old['definition'])!=fp(item['definition']):raise RuntimeError('Action changed; preserve '+item['id'])
        if not old:old=req('POST','/admin/business-actions',{k:item[k] for k in ['id','name','modelId','modelVersion','definition']})
        if not old['published_version']:old=req('POST',path+'/publish',{'version':old['version']})
        grant(token+':execute',item.get('roles'),item.get('copyPermission'));state[token]=old['published_version'];persist()
    for item in m['flows']:
        save_definition('flow-designs',item,BEFORE['flows'][item['id']]);publish('flow-designs',item['id'],BEFORE['flows'][item['id']]['published_version']+1)
    for item in m['models']:
        mid=item['id']
        if mid in BEFORE['models']:continue
        grant('model:'+mid+':read',item['readRoles'])
        for op in ['create','edit']:grant('model:'+mid+':'+op,item['writeRoles'])
        grant('model:'+mid+':delete',MANAGERS)
        scope(mid,'read','ALL',ALL if mid=='rd_score_rule' else LEADERS)
        scope(mid,'edit','ALL',MANAGERS)
        if mid=='rd_score':scope(mid,'read','PERSON_FIELD',MEMBERS,dict(field='person'))
        if mid=='rd_validation':
            scope(mid,'read','PERSON_FIELD',ALL,dict(field='owner'));scope(mid,'edit','PERSON_FIELD',MANAGERS+['RD_SALES'],dict(field='owner'))
    for key in ['score_state','score_rule','points_budget']:field_grant('rd_task',key,MANAGERS)
    for mid in ['rd_score','rd_score_rule']:
        for key in ['confirmed_by','confirmed_on']:field_grant(mid,key,MANAGERS)
    root=next(x['id'] for x in BEFORE['menus'] if x['id']=='menu:custom:783e5aa04d8c420fb2a5d199706b27a0')
    group=menu('review','积分与复盘','model-view:rd_score:main',root,80,ALL,'award')
    menu('score','研发积分确认','model:rd_score',group,10,MEMBERS+['RD_EXECUTIVE'],'award')
    menu('rule','研发积分规则','model:rd_score_rule',group,20,ALL,'settings')
    menu('validation','客户验证跟进','model:rd_validation',group,30,ALL,'handshake')
    menu('acceptance','待验收任务','model-view:rd_task:acceptance',group,40,MEMBERS,'clipboardCheck')
    menu('scoring','待积分定标','model-view:rd_task:scoring',group,50,MANAGERS,'settings')
    project_menu=next(x['id'] for x in BEFORE['menus'] if x['pageKey']=='model:rd_project')
    menu('customer','客户项目跟踪','model-view:rd_project:customer',project_menu,10,ALL,'handshake')
    menu('technical_review','待技术验收','model-view:rd_project:review',project_menu,20,LEADERS,'clipboardCheck')
    polish_menus()
    portal(m);state['manifestFingerprint']=fp(m);state['status']='INSTALLED';persist()
    print('Installed; no business/demo records or external amounts created.',flush=True)
if __name__=='__main__':main()


