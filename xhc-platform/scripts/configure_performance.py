"""Install reviewed, versioned performance configuration through audited APIs.
Never run at application startup. Preserve existing business and administrator edits.
"""
import json,sys
from copy import deepcopy
from pathlib import Path
import configure_research as base
ROOT=base.ROOT
base.RECEIPT=ROOT/'.local/performance-configuration.json'
base.state=json.loads(base.RECEIPT.read_text('utf-8')) if base.RECEIPT.exists() else {}
state=base.state;req=base.request;grant=base.grant;scope=base.scope
sys.path.insert(0,str(ROOT/'configurations/performance'))
from build_manifest import manifest,ALL,HR,MAN,REV,COM,LEAD
HR_ROOT='menu:custom:2458f4ca862b40d0848628c58534b956'
PM_ROOT='menu:custom:39ce77a20d6349a385c0f9e5916303ae'
SELF_ROOT='menu:custom:880c9b843b4e478187ca7ac6acaac3fe'

def category(kind,name,parent=None):
 key=f'category:{kind}:{parent}:{name}'
 if key in state:return state[key]
 rows=req('GET','/admin/engine-categories/'+kind+'?pageSize=1000'+('&parentId='+parent if parent else ''))['items']
 old=next((x for x in rows if x['name']==name and x.get('parentId')==parent),None)
 if old is None:old=req('POST','/admin/engine-categories/'+kind,dict(name=name,parentId=parent,description='绩效管理配置应用',sortOrder=60))
 state[key]=old['id'];base.persist();return old['id']

def menu(key,name,page,parent,roles,sort=10,icon='chart'):
 tag='menu:'+key
 if tag in state:return state[tag]
 r=req('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=parent,pageKey=page,icon=icon,sortOrder=sort,enabled=True,minLevel=0,description='绩效管理 · 后台配置应用'))
 state[tag]=r['id'];base.persist();grant(r['id'],roles,True);return r['id']

def protect(mid,key,read,write):
 tag=f'field:{mid}:{key}'
 if tag not in state:state[tag]=req('POST',f'/admin/model-security/{mid}/fields',{'field':key});base.persist()
 r=state[tag];grant(r['read_resource'],read,True);grant(r['write_resource'],write,True)

def employee_bindings():
 """A model has one canonical mount. Put shared/private-personal mounts in the employee area."""
 if state.get('employeeBindings'):return
 def move(id,page=None,parent=None):
  m=req('GET','/admin/menus/'+id);body={k:m[k] for k in ['name','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description','version']}
  if page is not None:body['pageKey']=page
  if parent is not None:body['parentId']=parent
  req('PUT','/admin/menus/'+id,body)
 self_root=req('GET','/admin/menus/'+SELF_ROOT)['parentId']
 move(state['menu:personal'],parent=self_root)
 ancestor=self_root
 while ancestor:
  state.pop('grant:'+ancestor,None);grant(ancestor,ALL)
  ancestor=req('GET','/admin/menus/'+ancestor)['parentId']
 reference_menu=menu('references','考核制度与周期','workspace',state['menu:personal'],ALL,999)
 for m in manifest['models']:
  if not (m['personal'] or m['id'] in ['pm_indicator','pm_scheme','pm_grade','pm_cycle']):continue
  mid=m['id'];move(state['menu:'+mid],page='model-view:'+mid+':main')
  if m['personal']:move(state['menu:mine:'+mid],page='model:'+mid)
  else:menu('ref:'+mid,m['name'],'model:'+mid,reference_menu,ALL)
 state['employeeBindings']=True;base.persist()

def install():
 base.a=base.login('admin')
 existing=req('GET','/admin/roles')
 for code,name in manifest['roles'].items():
  if not any(x['code']==code for x in existing):req('POST','/admin/roles',dict(code=code,name=name,description='绩效职责角色；由管理员分配真实成员，默认不扩大员工权限。'))
 cats={k:category(k,'绩效管理',category(k,'人事管理')) for k in ['models','flows']}
 # Models can reference each other's drafts. Sources need published versions, installed in dependency order.
 for m in manifest['models']:
  old=req('GET','/admin/models/'+m['id'],missing=True)
  if old is None:
   schema=deepcopy(m['schema']);schema.pop('recordSources',None);schema['workspace']['relations']=[]
   old=req('POST','/admin/models',dict(id=m['id'],name=m['name'],description=m['description'],schema=schema,categoryId=cats['models']))
   state['models:'+m['id']]=base.fingerprint(old['schema']);base.persist()
 for m in manifest['models']:
  base.install_definition('models',m,cats['models']);print('Model ready:',m['id'],flush=True)
 for perm in ['records:read','records:write','directory:select','portals:read','workflow:read','workflow:start','workflow:tasks','workflow:approve']:grant(perm,ALL)
 # Existing ancestors keep their grants and gain only the roles needed for this module.
 for ancestor in [HR_ROOT,PM_ROOT]:grant(ancestor,list(dict.fromkeys(HR+MAN+REV+COM+LEAD)))
 groups={}
 for i,section in enumerate(dict.fromkeys(m['section'] for m in manifest['models'])):groups[section]=menu('group:'+section,section,'workspace',PM_ROOT,list(dict.fromkeys(HR+MAN+REV+COM+LEAD+['PAYROLL_OPERATOR','PAYROLL_REVIEW'])),20+i*10,icon='layers')
 personal=menu('personal','我的绩效','workspace',SELF_ROOT,ALL,50)
 # Personal menu ancestors retain existing grants; standard EMPLOYEE already owns those ancestors.
 for i,m in enumerate(manifest['models']):
  mid=m['id'];rr=m['readRoles'];wr=m['writeRoles']
  menu(mid,m['name'],'model:'+mid,groups[m['section']],rr,i*10)
  if m['personal']:menu('mine:'+mid,m['name'],'model-view:'+mid+':mine',personal,ALL,i*10)
  for op,roles in [('read',rr),('create',m['createRoles']),('edit',wr),('delete',HR)]:grant('model:'+mid+':'+op,roles,True)
  if mid in ['pm_indicator','pm_scheme','pm_grade','pm_cycle','pm_template']:
   scope(mid,'read','ALL',ALL);scope(mid,'edit','ALL',HR)
  else:
   scope(mid,'read','ALL',list(dict.fromkeys(HR+COM+LEAD+(['PAYROLL_OPERATOR','PAYROLL_REVIEW'] if mid=='pm_reward' else []))))
   scope(mid,'edit','ALL',list(dict.fromkeys([x for x in wr if x in HR+COM+(['PAYROLL_OPERATOR','PAYROLL_REVIEW'] if mid=='pm_reward' else [])])))
   for field in ['person','manager','reviewer']:
    if any(f['key']==field for f in m['schema']['fields']):
     scope(mid,'read','PERSON_FIELD',rr,{'field':field})
     if (field=='person' and mid in ['pm_goal','pm_progress','pm_self','pm_ack','pm_appeal']) or (field=='reviewer' and mid=='pm_feedback'):scope(mid,'edit','PERSON_FIELD',wr,{'field':field})
     if field=='manager' and mid in ['pm_goal','pm_progress','pm_review','pm_improvement']:scope(mid,'edit','PERSON_FIELD',[x for x in MAN+REV if x in wr],{'field':field})
 # Review drafts are unavailable to employees entirely; final publication is a separate private snapshot.
 protect('pm_appeal','resolution',ALL,REV+COM)
 scope('pm_goal','read','RELATED_PERSON',ALL,{'model':'pm_feedback','relation':'goal','person':'reviewer'})
 for a in manifest['actions']:
  rows=req('GET',f"/admin/business-actions?modelId={a['modelId']}&modelVersion=1")
  old=next((x for x in rows if x['id']==a['id']),None)
  if old is None:old=req('POST','/admin/business-actions',{k:a[k] for k in ['id','name','modelId','modelVersion','definition']})
  if base.fingerprint(old['definition'])!=base.fingerprint(a['definition']):raise RuntimeError('Preserved changed action: '+a['id'])
  if not old['published_version']:req('POST','/admin/business-actions/'+a['id']+'/publish',{'version':old['version']})
  grant('action:'+a['id']+':execute',a['roles'],True)
 for flow in manifest['flows']:
  base.install_definition('flow-designs',flow,cats['flows']);grant('flow:'+flow['id']+':start',flow['startRoles'],True)
 employee_bindings()
 if not state.get('templateBinding'):
  m=req('GET','/admin/menus/'+state['menu:pm_template'])
  body={k:m[k] for k in ['name','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description','version']};body['pageKey']='model-view:pm_template:main';req('PUT','/admin/menus/'+m['id'],body)
  menu('template_personal','岗位目标模板','model:pm_template',state['menu:personal'],ALL,0)
  state['templateBinding']=True;base.persist()
 install_portal()
 state['status']='INSTALLED';state['manifestHash']=base.fingerprint(manifest);base.persist()
 print('Performance configuration installed; no real employee authority or payroll changed.',flush=True)

def install_portal():
 if state.get('portal'):return
 roles=list(dict.fromkeys(HR+MAN+COM+LEAD))
 audience=[dict(type='ROLE',id=r,descendants=False,minLevel=0,maxLevel=100) for r in roles]
 # Reuse the approved company visual configuration, with independent content and live sources.
 source=req('GET','/admin/portals/502c2f64-4b60-44b8-8514-ea88d20aa17a')['configuration']
 c={k:deepcopy(v) for k,v in source.items() if k not in ['widgets','pages','dashboard','audience','name','banner']}
 c.update(name='绩效管理工作台',audience=audience,isDefault=False,autoAssign=False,priority=35,pages=[dict(id='overview',title='绩效总览'),dict(id='evaluation',title='评价与校准'),dict(id='development',title='结果与发展')],columns=12,gap=20)
 c['dashboard']={'enabled':True,'defaultPeriod':'year'}
 c['navigation'].update(icon='chart',description='目标共识、绩效评价、面谈改进与奖金核对。')
 c['banner']=deepcopy(source['banner']);c['banner'].update(title='以目标凝聚团队，以事实评价贡献',subtitle='考核进度、评价质量与人才发展，来自统一绩效业务记录。')
 def metric(id,label,mid,field=None,agg='count',unit='份'):
  return dict(id=id,label=label,domain='performance',sourceType='model',sourceId=mid,schemaVersion=1,aggregation=agg,valueField=field or '',timeMode='snapshot',unit=unit,precision=2,description='当前权限内的真实绩效记录')
 def widget(id,t,title,page='overview',span=6,**kw):return dict(id=id,type=t,title=title,pageId=page,span=span,mobileVisible=True,desktopVisible=True,mobileOrder=0,**kw)
 widgets=[widget('quick','links','绩效工作入口',span=12,menuIds=[state['menu:'+k] for k in ['pm_cycle','pm_goal','pm_self','pm_review','pm_calibration','pm_result']]),widget('progress','kpi','考核组织概览',span=12,analysis={'metrics':[metric('goal','目标责任书','pm_goal'),metric('self','自评记录','pm_self'),metric('review','主管评价','pm_review'),metric('result','已发布结果','pm_result')]}),widget('tasks','work','待办评价与复核',span=4,mode='tasks'),widget('goals','records','目标责任书',span=8,sourceId='pm_goal'),widget('results','records','最新发布结果',sourceId='pm_result'),widget('followup','records','过程跟进',sourceId='pm_progress'),widget('reviews','records','主管评分',page='evaluation',sourceId='pm_review'),widget('calibrations','records','校准与发布',page='evaluation',sourceId='pm_calibration'),widget('score','kpi','发布评分',page='evaluation',span=12,analysis={'metrics':[metric('average','发布平均分','pm_result','final_score','avg','分'),metric('appeals','申诉记录','pm_appeal'),metric('feedback','协作反馈','pm_feedback')]}),widget('ack','records','面谈与确认',page='development',sourceId='pm_ack'),widget('appeals','records','申诉裁决',page='development',sourceId='pm_appeal'),widget('improvement','records','改进计划',page='development',sourceId='pm_improvement'),widget('reward','records','绩效奖金核对',page='development',sourceId='pm_reward'),widget('notice','text','评价口径',page='evaluation',span=12,blocks=[dict(type='paragraph',text='加权评分与目标责任书逐项核对，自评和协作反馈保留事实依据。发布分数是原发布快照；申诉裁决单独追溯，奖金核对采用获批更正。强制分布、末位淘汰与自动降薪未默认启用。')])]
 for w in widgets:
  w['appearance']={'icon':'chart','accent':'#3567bd','caption':'实时读取权限范围内的绩效业务记录','emphasis':'primary' if w['type']=='kpi' else 'standard'}
  if w['id']=='tasks':w['sourceId']=next(v for k,v in state.items() if k.startswith('category:flows:') and k.endswith(':绩效管理'))
  for m in w.get('analysis',{}).get('metrics',[]):
   m['timeMode']='period';m['dateField']='release_on' if m['sourceId']=='pm_result' else '@created'
 for id,typ,title,dim,agg,value,chart in [('grade_distribution','composition','发布等级分布','grade','count','','donut'),('department_score','ranking','部门发布评分对比','department','avg','final_score','bar'),('score_trend','trend','发布评分趋势','period','avg','final_score','line')]:
  m=metric('result',title,'pm_result',value,agg,'份' if agg=='count' else '分');m.update(dateField='release_on',timeMode='period',description='原发布快照；获批申诉在裁决记录中追溯')
  widgets.append(widget(id,typ,title,page='evaluation',span=12 if typ=='trend' else 6,analysis={'metrics':[m],'dimension':dim,'chart':chart,'accent':'#3567bd'},appearance={'icon':'chart','accent':'#3567bd','caption':'按发布期间及当前授权范围汇总','emphasis':'standard'}))
 for i,w in enumerate(widgets):w['mobileOrder']=i
 c['widgets']=widgets
 p=req('POST','/admin/portals',{**c,'categoryId':category('portals','绩效管理')});state['portal']=p['id'];base.persist()
 req('POST','/admin/portals/'+p['id']+'/publish',{'version':p['version']})
 menu('overview','绩效工作台','portal:'+p['id'],PM_ROOT,roles,0)

if __name__=='__main__':install()
