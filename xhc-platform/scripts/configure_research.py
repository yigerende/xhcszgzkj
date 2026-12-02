"""Install reviewed R&D configuration through authenticated, audited admin APIs only.
Existing user edits are preserved. Receipts contain configuration IDs, never credentials.
"""
import json,sys,hashlib
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT,login,call
MANIFEST=ROOT/'configurations/research/manifest.json'
RECEIPT=ROOT/'.local/research-configuration-receipt.json'
state=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {}
a=None
UPGRADE="--reviewed-upgrade" in sys.argv
def persist():RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def request(method,path,body=None,missing=False):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if missing and r.status_code==404:return None
 if r.status_code>=400:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:600]}')
 return r.json() if r.content else None
def fingerprint(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def category(kind,name):
 rows=request('GET','/admin/engine-categories/'+kind+'?pageSize=1000')['items'];old=next((r for r in rows if r['name']==name),None)
 if old:return old['id']
 return request('POST','/admin/engine-categories/'+kind,dict(name=name,description='研发管理正式配置',sortOrder=30,version=0))['id']
def role_rule(role):return dict(subjectType='ROLE',subjectId=role,minLevel=0,maxLevel=100,includeDescendants=False)
def grant(resource,roles,replace=False):
 key='grant:'+resource
 if key in state:return
 old=request('GET','/admin/access/resources/'+resource);r=old['resource'];rules=[] if replace else old['rules']
 for role in roles:
  if not any(x['subjectType']=='ROLE' and x['subjectId']==role for x in rules):rules.append(role_rule(role))
 request('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=rules))
 state[key]=True;persist()
def scope(mid,operation,kind,roles,configuration=None):
 key='scope:'+mid+':'+operation+':'+kind+':'+fingerprint(configuration or {})[:10]
 if key not in state:
  r=request('POST',f'/admin/model-security/{mid}/scopes',dict(operation=operation,scope=kind,configuration=configuration or {}));state[key]=r['resourceId'];persist()
 grant(state[key],roles,True)
def menu(key,name,page,parent=None,sort=0,roles=None):
 state.setdefault('menus',{})
 if key in state['menus']:return state['menus'][key]
 all=request('GET','/admin/menus');old=next((r for r in all if page and r['pageKey']==page),None)
 if old:mid=old['id']
 else:mid=request('POST','/admin/menus',dict(name=name,kind='TOP_MENU' if parent is None else 'SIDE_MENU',parentId=parent,pageKey=page,icon='layers',sortOrder=sort,enabled=True,minLevel=0,description='研发管理 · 后台配置应用'))['id']
 state['menus'][key]=mid;persist();grant(mid,roles or ['ADMIN'],True);return mid
def install_definition(kind,item,category_id):
 mid=item['id'];key=kind+':'+mid;path='/admin/'+kind;prop='schema' if kind=='models' else 'definition';body={k:deepcopy(item[k]) for k in ['id','name',prop]}
 if kind=='models':body['description']=item['description']
 old=request('GET',path+'/'+mid,missing=True)
 if old is None:
  old=request('POST',path,{**body,'categoryId':category_id});state[key]=fingerprint(old[prop]);persist()
 elif fingerprint(old[prop])!=fingerprint(body[prop]):
  if state.get(key)!=fingerprint(old[prop]):raise RuntimeError(f'{mid} has user edits; preserved. Review configuration before replacing.')
  if old['published_version'] and not UPGRADE:raise RuntimeError('Reviewed upgrade flag required: '+mid)
  old=request('PUT',path+'/'+mid,{**body,'version':old['version']});state[key]=fingerprint(old[prop]);persist()
 if not old['published_version']:
  old=request('POST',path+'/'+mid+'/publish',{'version':old['version']})
 elif fingerprint(request('GET',path+'/'+mid+'/versions/'+str(old['published_version']))[prop])!=fingerprint(body[prop]):
  if not UPGRADE:raise RuntimeError(f'{mid} requires a reviewed new-version deployment; current release preserved.')
  old=request('POST',path+'/'+mid+'/publish',{'version':old['version']})
 state[key]=fingerprint(old[prop]);persist();return old

def main():
 global a
 m=json.loads(MANIFEST.read_text('utf-8'));a=login('admin')
 roles=request('GET','/admin/roles')
 for code,name in m['roles'].items():
  if not any(r['code']==code for r in roles):request('POST','/admin/roles',dict(code=code,name=name,description='研发配置应用角色；由管理员按真实职责分配成员。'))
 cats={k:category(k,'研发管理') for k in ['models','flows']}
 # All draft definitions first, then publish, so cross-model references are configurable without circular releases.
 for model in m['models']:
  old=request('GET','/admin/models/'+model['id'],missing=True)
  if old is None:
   body={k:deepcopy(model[k]) for k in ['id','name','description','schema']};old=request('POST','/admin/models',{**body,'categoryId':cats['models']});state['models:'+model['id']]=fingerprint(old['schema']);persist()
 versions={}
 for model in m['models']:
  ready=install_definition('models',model,cats['models']);versions[model['id']]=ready['published_version'];print('Model ready:',model['id'],flush=True)
 state['modelVersions']=versions;persist()
 all_roles=['ADMIN',*m['roles']];members=['ADMIN','RD_MEMBER','RD_MANAGER'];managers=['ADMIN','RD_MANAGER'];finance=['ADMIN','RD_FINANCE','RD_EXECUTIVE']
 root=menu('root','研发管理',None,sort=45,roles=all_roles)
 for key,name,page,sort,roles in [
  ('projects','研发项目','model:rd_project',10,all_roles),('project_board','项目看板','model-view:rd_project:board',15,all_roles),('mine','我的任务','model-view:rd_task:mine',20,members),('tasks','任务台账','model:rd_task',30,all_roles),('board','任务看板','model-view:rd_task:board',35,members),('schedule','研发排期','model-view:rd_task:schedule',40,members),('initiation','项目立项','model:rd_request',50,all_roles),('hours','工时管理','model:rd_hours',60,members),('deliveries','交付资料','model:rd_delivery',65,all_roles),('changes','变更与整改','model:rd_change',70,members),('global','全局项目管理','model-view:rd_project:global',999,finance+['RD_MANAGER'])]:menu(key,name,page,root,sort,roles)
 for i,mid in enumerate(['rd_attendance','rd_labor_cost','rd_revenue']):menu(mid,next(x['name'] for x in m['models'] if x['id']==mid),'model:'+mid,state['menus']['global'],10+i,finance)
 for permission in ['records:read','records:write','directory:select','portals:read','workflow:read','workflow:start','documents:read']:
  grant(permission,all_roles)
 for permission in ['workflow:tasks','workflow:approve','documents:publish']:grant(permission,managers)
 for permission in ['documents:write','documents:share','documents:download']:grant(permission,members)
 for model in m['models']:
  mid=model['id'];grant('model:'+mid+':read',model['readRoles'],True)
  for op in ['create','edit']:grant('model:'+mid+':'+op,model.get('createRoles',model['writeRoles']) if op=='create' else model['writeRoles'],True)
  grant('model:'+mid+':delete',['ADMIN','RD_MANAGER'] if mid not in ['rd_attendance','rd_labor_cost','rd_revenue'] else ['ADMIN','RD_FINANCE'],True)
  scope(mid,'read','ALL',finance if mid in ['rd_attendance','rd_labor_cost','rd_revenue'] else ['ADMIN','RD_MANAGER','RD_EXECUTIVE']+(['RD_FINANCE'] if mid=='rd_project' else []))
  scope(mid,'edit','ALL',['ADMIN','RD_FINANCE'] if mid in ['rd_attendance','rd_labor_cost','rd_revenue'] else managers)
 for mid,key in [('rd_project','applicant'),('rd_project','manager'),('rd_task','assignee'),('rd_task','reviewer'),('rd_hours','person'),('rd_change','owner'),('rd_delivery','submitted_by')]:
  scope(mid,'read','PERSON_FIELD',all_roles,{'field':key})
  if mid not in ['rd_project','rd_delivery']:scope(mid,'edit','PERSON_FIELD',members,{'field':key})
 scope('rd_project','read','RELATED_PERSON',members,{'model':'rd_task','relation':'project','person':'assignee'})
 # Protect reassignment from assignee-led privilege escalation. Managers retain explicit field write grants.
 for mid,keys in [('rd_task',['project','assignee','reviewer','plan_start','plan_end','estimated_hours','acceptance']),('rd_hours',['review_note']),('rd_project',['manager'])]:
  for key in keys:
   r=request('POST','/admin/model-security/'+mid+'/fields',{'field':key});grant(r['write_resource'],managers,True)
 action_versions={}
 for configured_action in m['actions']:
  action=deepcopy(configured_action);action['modelVersion']=versions[action['modelId']]
  for step in action['definition'].get('steps',[]):step['targetVersion']=versions[step['targetModel']]
  for prior_version in range(1,action['modelVersion']):
   if any(x['id']==action['id'] for x in request('GET','/admin/business-actions?modelId='+action['modelId']+'&modelVersion='+str(prior_version))):action['id']+='_m'+str(action['modelVersion']);break
  path='/admin/business-actions/'+action['id'];old=next((r for r in request('GET','/admin/business-actions?modelId='+action['modelId']+'&modelVersion='+str(action['modelVersion'])) if r['id']==action['id']),None)
  if old is None:old=request('POST','/admin/business-actions',{k:action[k] for k in ['id','name','modelId','modelVersion','definition']})
  if fingerprint(old['definition'])!=fingerprint(action['definition']):
   if not UPGRADE or state.get('action:'+action['id'])!=fingerprint(old['definition']):raise RuntimeError('Existing action differs; preserved: '+action['id'])
   old=request('PUT',path,dict(version=old['version'],name=action['name'],definition=action['definition']));old=request('POST',path+'/publish',{'version':old['version']})
  state['action:'+action['id']]=fingerprint(action['definition']);persist()
  if not old['published_version']:old=request('POST',path+'/publish',{'version':old['version']})
  action_versions[action['id']]=old['published_version']
  grant('action:'+action['id']+':execute',action['roles'],True)
 for configured_flow in m['flows']:
  flow=deepcopy(configured_flow);flow['definition']['modelVersion']=versions[flow['definition']['modelId']]
  for node in flow['definition']['nodes']:
   for bindings in node.get('hooks',{}).values():
    for binding in bindings:binding['version']=action_versions[binding['id']]
  install_definition('flow-designs',flow,cats['flows']);grant('flow:'+flow['id']+':start',['ADMIN','RD_MANAGER','RD_SALES'],True)
 install_portal(m,all_roles)
 state['manifestHash']=fingerprint(m);state['status']='INSTALLED';persist()
 print('R&D configuration installed. No business records, payroll or external amounts were fabricated.',flush=True)

def install_portal(m,roles):
 if state.get('portalInstalled'):return
 rows=request('GET','/admin/portals?pageSize=1000')['items'];p=next((r for r in rows if r.get('preset_key')=='research'),None)
 if p is None:raise RuntimeError('Research portal preset missing; preserve existing portals and review setup.')
 old=request('GET','/admin/portals/'+p['id']);state.setdefault('portalBefore',old);persist()
 c=deepcopy(old['configuration']);c.update(name='研发门户',autoAssign=False,isDefault=False,columns=12,gap=20,pages=[dict(id='main',title='研发工作台'),dict(id='business',title='投入与产出')],audience=[dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in roles],banner=dict(visible=True,title='让每一项研发，都有清晰的进度与成果',subtitle='从客户立项到任务交付，项目、人员、工时与经营来源在这里协同。',showGreeting=False))
 def widget(id,type,title,span=6,**kw):return dict(id=id,type=type,title=title,span=span,pageId='main',mobileVisible=True,desktopVisible=True,mobileOrder=len(c.get('widgets',[])),**kw)
 def measure(id,label,model,field='',aggregation='count',unit='项',pending=False):return dict(id=id,label=label,domain='research',sourceType='pending' if pending else 'model',sourceId=model,schemaVersion=0 if pending else state['modelVersions'][model],aggregation=aggregation,valueField=field,timeMode='snapshot',unit=unit,precision=2,description='来源尚未接通；不作估算' if pending else '当前授权范围内的记录')
 widgets=[widget('rd_quick','links','研发常用入口',12,menuIds=[state['menus'][k] for k in ['projects','mine','initiation','hours','deliveries']]),widget('rd_kpi','kpi','研发工作概览',12,analysis={'metrics':[measure('projects','授权项目','rd_project'),measure('tasks','授权任务','rd_task'),measure('hours','登记工时（含待确认）','rd_hours','hours','sum','h')]}),widget('rd_tasks','records','研发任务',8,sourceId='rd_task'),widget('rd_work','work','待处理审批',4,mode='tasks'),widget('rd_projects','records','研发项目',8,sourceId='rd_project'),widget('rd_calendar','calendar','近期日程',4),widget('rd_delivery','records','交付资料',8,sourceId='rd_delivery'),widget('rd_notes','text','协作说明',4,blocks=[dict(type='paragraph',text='立项只选择本次需要的任务。管理人员可在审批中分配，也可在任务台账调整负责人。'),dict(type='paragraph',text='开始任务、登记工时、提交文档版本与验收均留下操作证据。')]),widget('rd_economics','kpi','经营来源接入状态',12,analysis={'metrics':[measure('salary','人工成本','','','sum','元',True),measure('sales','金蝶销售金额','','','sum','元',True),measure('attendance','飞书出勤','','','sum','h',True)]}),widget('rd_sources','text','核算口径',12,blocks=[dict(type='paragraph',text='飞书考勤记录出勤事实；任务工时记录项目投入；人事工资按确认规则分摊人工成本；金蝶销售、回款和成本分别归集。未接通时显示待接入。'),dict(type='paragraph',text='项目贡献与人员贡献需明确收入归属、成本构成和期间后计算，不能把销售额直接当利润或个人绩效。')])]
 for i,w in enumerate(widgets):w['mobileOrder']=i
 for w in widgets[-2:]:w['pageId']='business'
 # Add content without replacing any administrator-added widgets from the preset.
 preset_ids={'research-metrics','research-work','research-apps','research-calendar','research-notices','research-records','research-indicators'}
 additions=[w for w in c.get('widgets',[]) if not str(w.get('id','')).startswith('research') and w.get('type') not in ['indicators','assistant']]
 # Original preset is preserved in receipt and portal immutable release history.
 if p['version']>2:
  for w in additions:
   if w['id'] not in {x['id'] for x in widgets}:w['pageId']='main';widgets.append(w)
 c['widgets']=widgets
 saved=request('PUT','/admin/portals/'+p['id'],dict(version=old['version'],configuration=c));request('POST','/admin/portals/'+p['id']+'/publish',{'version':saved['version']});state['portalInstalled']=p['id'];persist()

if __name__=='__main__':main()
