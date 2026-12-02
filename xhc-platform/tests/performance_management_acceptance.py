"""Real multi-identity performance lifecycle. Temporary business fixtures are always cleaned."""
import sys,json,uuid
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import configure_performance as install
import smoke
from smoke import check,checks,call
from fixture_cleanup import FixtureCleanup
OUT=ROOT/'docs/verification/performance-management';OUT.mkdir(parents=True,exist_ok=True)
sessions={};cleanup=None
def login(user):
 if user not in sessions:
  if user.startswith('demo_'):smoke.credentials[user]='admin'
  sessions[user]=smoke.login(user)
 return sessions[user]
def req(method,path,data=None,user='admin',expect=200):
 r=call(login(user),method,'/api'+path,**({'json':data} if data is not None else {}))
 if r.status_code!=expect:raise RuntimeError(f'{method} {path} as {user}: {r.status_code} {r.text[:700]}')
 return r.json() if r.content else None
def create(mid,data,user='demo_hr',draft=False):
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,draft=draft),user)
 cleanup.register('records',r['id']);return r
def ref(r):return {'id':r['id'],'label':r.get('title') or r['data']['title']}
def person(user):return {'id':user,'label':user}
def update(mid,r,patch,user,draft=False):
 r=req('GET',f"/models/{mid}/records/{r['id']}",user=user)
 return req('PUT',f"/models/{mid}/records/{r['id']}",dict(version=r['version'],data={**r['data'],**patch},draft=draft),user)
def start(mid,r,user):
 r=req('GET',f"/models/{mid}/records/{r['id']}",user=user)
 f=req('GET',f'/flows/catalog?modelId={mid}&modelVersion=1',user=user)[0]
 run=req('POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=f['version'],workflowRevision=f['revision'],recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4()),comment='临时验收：真实审批链路'),user)
 cleanup.register('runs',run['id']);return run
def approve(run,user,patch=None,decision='APPROVE'):
 d=req('GET','/flows/runs/'+run['id'],user=user)
 return req('POST','/flows/runs/'+run['id']+'/decision',dict(version=d['version'],recordVersion=d['recordVersion'],taskId=d['taskId'],decision=decision,comment='依据目标与业务证据核实，临时验收记录。',patch=patch or {}),user)
def action(mid,r,aid,target,user):
 r=req('GET',f"/models/{mid}/records/{r['id']}",user=user)
 body=dict(actionVersion=1,recordVersion=r['version'],requestId=str(uuid.uuid4()))
 response=req('POST',f"/models/{mid}/records/{r['id']}/actions/{aid}",body,user)
 print('Action:',aid,response,flush=True)
 ids=response.get('created',{})
 if isinstance(ids,dict):ids=[x for v in ids.values() for x in (v if isinstance(v,list) else [v])]
 if not ids:raise RuntimeError('Missing action-created record IDs')
 ids=[x['id'] if isinstance(x,dict) else x for x in ids]
 for id in ids:cleanup.register('records',id)
 check('Action replay is idempotent '+aid,req('POST',f"/models/{mid}/records/{r['id']}/actions/{aid}",body,user)==response)
 return req('GET',f'/models/{target}/records/'+ids[0],user=user)
def rejected(name,method,path,data,user,codes=(400,403,404,409)):
 r=call(login(user),method,'/api'+path,**({'json':data} if data is not None else {}));check(name,r.status_code in codes)
def roles():
 for user,extra in [('demo_hr',['PM_OPERATOR','PM_REVIEW']),('demo_manager',['PM_MANAGER','PM_EXECUTIVE']),('demo_quality',['PM_COMMITTEE'])]:
  current=next(x for x in req('GET','/admin/users') if x['username']==user)
  if not set(extra).issubset(current['roleIds']):req('PUT','/admin/access/users/'+user,dict(version=current['version'],orgId=current['orgId'],securityLevel=current['securityLevel'],roles=list(dict.fromkeys(current['roleIds']+extra)),positions=current['positionIds']))

def main():
 global cleanup
 roles();tag='PERF-VERIFY-'+uuid.uuid4().hex[:8]
 state=json.loads((ROOT/'.local/performance-configuration.json').read_text('utf-8'));portal=req('GET','/admin/portals/'+state['portal']);bad=deepcopy(portal['configuration']);next(w for w in bad['widgets'] if w['id']=='tasks')['sourceId']=str(uuid.uuid4())
 rejected('Invalid portal workflow category rejected','PUT','/admin/portals/'+state['portal'],dict(version=portal['version'],configuration=bad),'admin',codes=(400,))
 check('Portal category selector is server paginated',req('GET','/admin/portals/sources?kind=FLOW_CATEGORY&pageSize=10')['total']>=1)
 with FixtureCleanup() as cleanup:
  scheme=create('pm_scheme',dict(title=tag,code=tag,method='KPI + 目标管理',audience='临时测试人员',rules='按主管逐项加权，独立校准，不强制分布',bonus_policy='公司确认后生效',self_weight=0,manager_weight=100,status='已生效'))
  bands={}
  for grade,lo,hi,coefficient in [('A',90,100,1.2),('B',80,89.99,1),('C',60,79.99,.8),('D',0,59.99,0)]:bands[grade]=create('pm_grade',dict(title=tag+grade,scheme=ref(scheme),grade=grade,minimum=lo,maximum=hi,coefficient=coefficient,meaning='通用示例',status='已生效'))
  cycle=create('pm_cycle',dict(title=tag,scheme=ref(scheme),period=tag,kind='月度',start='2026-10-01',end='2026-10-31',goal_due='2026-10-05',self_due='2026-11-02',review_due='2026-11-05',appeal_due='2026-11-10',scope='隔离验收',status='目标制定'))
  common=dict(title=tag,person=person('demo_engineer'),manager=person('demo_manager'),department={'id':'company','label':'公司'},cycle=ref(cycle))
  items=[dict(code='quality',objective='电源方案交付质量',weight=60,target='验证一次通过',due='2026-10-31'),dict(code='delivery',objective='交付及时性',weight=40,target='按节点交付',due='2026-10-31')]
  bad={**common,'items':[{**r,'weight':10} for r in items],'alignment':'目标共识'}
  rejected('Weights must total 100','POST','/models/pm_goal/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=bad,draft=False),'demo_engineer')
  template=create('pm_template',dict(title=tag,job='验收岗位',items=items,alignment='由模板创建，员工自行确认',status='启用'))
  goal=action('pm_template',template,'pm_from_template','pm_goal','demo_engineer')
  goal=update('pm_goal',goal,{**common,'items':items,'alignment':'按目标完成并提供业务证据'},'demo_engineer')
  rejected('Cannot apply for another employee','POST','/models/pm_goal/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={**goal['data'],'person':person('demo_sales')},draft=False),'demo_engineer')
  run=start('pm_goal',goal,'demo_engineer')
  state=json.loads((ROOT/'.local/performance-configuration.json').read_text('utf-8'));category=next(v for k,v in state.items() if k.startswith('category:flows:') and k.endswith(':绩效管理'))
  inbox=req('GET','/flows/inbox?mode=tasks&categoryId='+category,user='demo_manager')
  check('Category-filtered portal inbox contains only performance flows',any(x['id']==run['id'] for x in inbox['items']) and all(x['workflow_id'].startswith('pm_') for x in inbox['items']))
  approve(run,'demo_manager');approve(run,'demo_engineer')
  check('Goal approved with manager and employee signatures',req('GET','/models/pm_goal/records/'+goal['id'],user='demo_engineer')['approval_status']=='APPROVED')
  rejected('Approved target cannot change','PUT','/models/pm_goal/records/'+goal['id'],dict(version=999,data={'title':'tamper'},draft=False),'demo_engineer')
  progress=create('pm_progress',dict(title=tag,goal=ref(goal),happened='2026-10-30',kind='阶段复盘',completion=90,progress='已完成台架验证，业务资料可核对',next_step='补齐最后交付资料'),'demo_engineer')
  selfr=action('pm_goal',goal,'pm_start_self','pm_self','demo_engineer')
  rows=[{**r,'self_score':95,'evidence':'已完成并有可核对交付记录'} for r in selfr['data']['basis']]
  payload=dict(version=selfr['version'],data={**selfr['data'],'scores':rows[:1],'summary':'自评'},draft=False)
  rejected('Cannot omit a target','PUT','/models/pm_self/records/'+selfr['id'],payload,'demo_engineer')
  payload['data']['scores']=deepcopy(rows);payload['data']['scores'][0]['weight']=99
  rejected('Cannot alter confirmed weight','PUT','/models/pm_self/records/'+selfr['id'],payload,'demo_engineer')
  payload['data']['scores']=deepcopy(rows);payload['data']['scores'][0]['self_score']=101
  rejected('Cannot score beyond 100','PUT','/models/pm_self/records/'+selfr['id'],payload,'demo_engineer')
  rejected('Manager cannot edit employee self-assessment draft','PUT','/models/pm_self/records/'+selfr['id'],dict(version=selfr['version'],data={**selfr['data'],'scores':rows,'summary':'替员工修改'},draft=False),'demo_manager')
  selfr=update('pm_self',selfr,dict(scores=rows,summary='交付完成，保留事实证据'),'demo_engineer')
  check('Server computes weighted self total',selfr['data']['total']==95)
  run=start('pm_self',selfr,'demo_engineer');approve(run,'demo_manager')
  review=action('pm_self',selfr,'pm_start_review','pm_review','demo_manager')
  rejected('Employee cannot read unpublished manager score','GET','/models/pm_review/records/'+review['id'],None,'demo_engineer')
  review=update('pm_review',review,dict(scores=[{**r,'score':90 if i==0 else 80,'reason':'依据测试记录与交付日期核实'} for i,r in enumerate(review['data']['basis'])],strengths='质量稳定，交付明确',gaps='加强过程同步'),'demo_manager')
  check('Server computes weighted manager total',review['data']['total']==86)
  run=start('pm_review',review,'demo_manager');approve(run,'demo_hr')
  calibration=action('pm_review',review,'pm_start_calibration','pm_calibration','demo_hr')
  calibration=update('pm_calibration',calibration,dict(adjustment=2,reason='跨项目协作贡献经复核加 2 分',release_on='2026-10-30',grade_rule=ref(bands['B'])),'demo_hr')
  check('Calibration recomputes score and coefficient',calibration['data']['final_score']==88 and calibration['data']['coefficient']==1)
  rejected('Cannot select inconsistent grade','PUT','/models/pm_calibration/records/'+calibration['id'],dict(version=calibration['version'],data={**calibration['data'],'grade_rule':ref(bands['A'])},draft=False),'demo_hr')
  run=start('pm_calibration',calibration,'demo_hr');approve(run,'demo_quality')
  results=req('GET','/models/pm_result/records?pageSize=1000&q='+tag)['items'];result=next(req('GET','/models/pm_result/records/'+x['id']) for x in results if x['data'].get('title')==tag);cleanup.register('records',result['id']);check('Published result links exact calibration',result['data']['calibration']['id']==calibration['id'])
  check('Approval publishes a private immutable result',result['data']['final_score']==88)
  rejected('Other employee cannot read result','GET','/models/pm_result/records/'+result['id'],None,'demo_sales')
  rejected('Cannot manually fabricate result','POST','/models/pm_result/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=result['data'],draft=False),'demo_quality')
  ack=create('pm_ack',dict(title=tag,result=ref(result),interview_on='2026-10-30',attitude='已知悉，另提申诉',summary='就交付节点证据进行面谈',plan='复核补充材料'),'demo_engineer')
  run=start('pm_ack',ack,'demo_engineer');approve(run,'demo_manager')
  appeal=create('pm_appeal',dict(title=tag,result=ref(result),final_score=92,grade_rule=ref(bands['A']),reason='补充交付证明，请重新核对'),'demo_engineer')
  run=start('pm_appeal',appeal,'demo_engineer');approve(run,'demo_hr',{'resolution':'证据属实，建议重新核分'});approve(run,'demo_quality',{'resolution':'委员会确认补充证据，批准 92 分及对应等级系数'})
  reward_data=dict(title=tag,result=ref(result),has_appeal='否',apply_period='2026-11',group=tag,base_amount=1000,basis='测试奖金基数，非真实薪资',status='待核对')
  rejected('Cannot ignore approved appeal in reward','POST','/models/pm_reward/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=reward_data,draft=False),'demo_hr')
  reward=create('pm_reward',{**reward_data,'has_appeal':'是','appeal':ref(appeal)},'demo_hr')
  check('Reward uses approved appeal coefficient',reward['data']['effective_score']==92 and reward['data']['amount']==1200)
  run=start('pm_reward',reward,'demo_hr');approve(run,'demo_manager')
  check('Payroll is reviewed evidence only',req('GET','/models/pm_reward/records/'+reward['id'],user='demo_hr')['approval_status']=='APPROVED')
  improvement=create('pm_improvement',dict(title=tag,result=ref(result),start='2026-11-01',end='2026-11-30',problem='加强跨部门沟通',actions=[dict(item='每周同步项目风险',owner=person('demo_engineer'),due='2026-11-30',support='主管每周辅导')],status='待启动'),'demo_hr')
  run=start('pm_improvement',improvement,'demo_hr');approve(run,'demo_engineer');approve(run,'demo_manager')
  portal=json.loads((ROOT/'.local/performance-configuration.json').read_text('utf-8'))['portal']
  metrics=req('GET',f'/portal/{portal}/analytics/score?from=2026-01-01&to=2026-12-31',user='demo_manager')['metrics']
  check('Portal reads live published results',next(x for x in metrics if x['id']=='average')['value']==88)
  for size in [10,50,100,1000]:
   page=req('GET',f'/models/pm_goal/records?page=1&pageSize={size}',user='demo_engineer');check('Backend pagination '+str(size),page['total']>=1 and len(page['items'])<=size)
  proof=dict(goal=goal['id'],self=selfr['id'],review=review['id'],calibration=calibration['id'],result=result['id'],appeal=appeal['id'],reward=reward['id'],portal=portal)
  OUT.joinpath('lifecycle-proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf-8')
 OUT.joinpath('api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
 print('Lifecycle complete. Exact-ID temporary business fixtures cleaned; audit preserved.',flush=True)
if __name__=='__main__':main()
