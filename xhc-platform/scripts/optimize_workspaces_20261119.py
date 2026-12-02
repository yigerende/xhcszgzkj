"""Apply reviewed incremental configurations through versioned APIs; never reset an application."""
import sys,json,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT,login,call
from cleanup_test_data import rows
from audit import literal
OUT=ROOT/'.local/ux-workspace-config-20261119'
PUBLIC=ROOT/'docs/verification/system-ux-optimization-20261119/workspace-configuration.json'

def main():
 a=login('admin');OUT.mkdir(exist_ok=True);receipts=[]
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:500]);return r.json()
 def record(base,id,title,model,fields,**display):
  w=copy.deepcopy(base);w.update(id=id,title=title,type='records',sourceId=model,recordView='main',mode='',query='');w.pop('analysis',None);w.pop('recordScope',None)
  w['recordDisplay']=dict(fields=fields,statusField='',dueField='',completedField='',closedValues=[],overdueOnly=False,dataScope='AUTHORIZED',personField='',**{})
  w['recordDisplay'].update(display);w['appearance']['caption']='来自授权业务记录，可进入原单据办理';return w
 def metric(base,id,label,model,**extra):
  m=copy.deepcopy(base);m.update(id=id,label=label,sourceId=model,sourceType='model',schemaVersion=req('GET','/admin/models/'+model)['published_version'],scopeMode='authorized',scopePersonField='',statuses=[],filters=[],valueField='',timeMode='snapshot',dateField='@created',aggregation='count',description='按当前权限统计来源记录，点击查看同口径明细');m.update(extra);return m
 for item in req('GET','/admin/portals?pageSize=100')['items']:
  name=item['name'];pid=item['id']
  if '移动工作台' not in name and name!='企业通讯录':continue
  receipt=OUT/(pid+'-after.json')
  if receipt.exists():
   after=json.loads(receipt.read_text('utf8'));before=json.loads((OUT/(pid+'-before.json')).read_text('utf8'));receipts.append(dict(kind='portal',id=pid,name=name,before=before['publishedVersion'],after=after['publishedVersion']));continue
  p=req('GET','/admin/portals/'+pid);c=copy.deepcopy(p['configuration']);ws=c['widgets'];by={w['id']:w for w in ws}
  current=rows('SELECT configuration FROM portal_release WHERE template_id='+literal(pid)+' AND version='+str(p['publishedVersion']))[0]['configuration']
  assert current==p['configuration'],('Unpublished changes preserved; apply separately',name)
  if name=='企业通讯录':
   for w in ws:
    if w.get('directoryProfile'):w['directoryProfile']['overview']=True
  else:
   for w in ws:
    w.setdefault('appearance',{}).update(emptyState='compact')
    if w['type'] in ['work','notices','calendar','messages','records','crmRecords']:w['appearance']['mobilePreviewLimit']=3
   if name.startswith('客户'):
    by['my_customers']['title']='今天需要跟进';by['my_customers']['mode']='due';by['my_customers']['appearance']['caption']='按计划跟进日筛选，仅展示当前授权客户'
    late=copy.deepcopy(by['my_customers']);late.update(id='overdue_customers',title='逾期跟进',mode='overdue');late['appearance']['caption']='已到跟进期限的客户；未建跟进记录单独维护';ws.append(late)
    by['my_followups']['title']='最近跟进记录'
   elif name.startswith('研发'):
    late=copy.deepcopy(by['my_tasks']);late.update(id='overdue_tasks',title='需要跟进的延期任务');late['recordDisplay']['overdueOnly']=True;late['appearance']['caption']='预计结束已过且未完成，打开原任务核对阻塞原因';ws.append(late)
   elif name.startswith('采购'):
    late=copy.deepcopy(by['my_delivery']);late.update(id='overdue_delivery',title='交期异常');late['recordDisplay']['overdueOnly']=True;ws.append(late)
   elif name.startswith('人事'):
    ws.append(record(by['hr_services'],'contracts_due','未来 30 天到期合同','hr_contract',['person','contract_no','end'],statusField='status',dueField='end',closedValues=['已解除'],dueWithinDays=30))
    base=by['module_summary']['analysis']['metrics'][0]
    by['module_summary']['analysis']['metrics']=[metric(base,'onboarding','入职办理','hr_onboarding',statuses=['DRAFT','PENDING','RETURNED']),metric(base,'probation','转正办理','hr_probation',statuses=['DRAFT','PENDING','RETURNED']),metric(base,'transfers','调动办理','hr_transfer',statuses=['DRAFT','PENDING','RETURNED']),metric(base,'offboarding','离职交接','hr_offboarding',statuses=['DRAFT','PENDING','RETURNED'])]
   elif name.startswith('财务'):
    base=by['module_summary']['analysis']['metrics'][0]
    by['module_summary']['title']='工资办理进度'
    by['module_summary']['analysis']['metrics']=[metric(base,'active_batches','核算中批次','pay_batch',filters=[dict(field='status',value='核算中')]),metric(base,'draft_calculation','待提交核算','pay_calculation',statuses=['DRAFT']),metric(base,'policy_check','政策待核对','pay_calculation',filters=[dict(field='policy_check',value='未核对')]),metric(base,'review','审批中核算','pay_calculation',statuses=['PENDING']),metric(base,'returned','退回核对','pay_calculation',statuses=['RETURNED']),metric(base,'confirmed','已确认结果','pay_result'),metric(base,'payment','发放登记','pay_payment'),metric(base,'closed_batches','已关账批次','pay_batch',filters=[dict(field='status',value='已关账')])]
    by['module_summary']['appearance']['caption']='批次与人员记录分别计数；发放登记不代表银行或金蝶回执'
    by['batches']['recordDisplay']['fields']=['period','expected_count','generated_count','confirmed_count'];by['batches']['recordDisplay']['statusField']='status'
    ws.append(record(by['batches'],'calculations','核算与差异说明','pay_calculation',['person','period','policy_check','gross']))
   # Actual work precedes shortcuts; no extra tabs or per-module runtime branches.
   order=['daily_tasks','module_summary']+[w['id'] for w in ws if w['id'].startswith('overdue_') or w['id']=='contracts_due']+['daily_shortcuts']
   rest=[w['id'] for w in ws if w['id'] not in order]
   for i,id in enumerate(order+rest):next(w for w in ws if w['id']==id)['mobileOrder']=i
  (OUT/(pid+'-before.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf8')
  if '--apply' in sys.argv:
   saved=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=c));after=req('POST','/admin/portals/'+pid+'/publish',dict(version=saved['version']));receipt.write_text(json.dumps(after,ensure_ascii=False,indent=2),'utf8');receipts.append(dict(kind='portal',id=pid,name=name,before=p['publishedVersion'],after=after['publishedVersion']));print('PUBLISHED',name,after['publishedVersion'],flush=True)
  else:print('PREPARED',name,flush=True)
 trade=next(c for c in req('GET','/admin/crm/configs') if c['key']=='trade')['data']
 for fid in dict.fromkeys(trade.get('workflows',{}).values()):
  if not fid:continue
  f=req('GET','/admin/flow-designs/'+fid)
  if f['definition'].get('startMode')=='BUSINESS':continue
  current=rows('SELECT definition FROM workflow_current_release WHERE workflow_id='+literal(fid)+' AND version='+str(f['published_version']))[0]['definition'];assert current==f['definition'],('Unapplied workflow changes preserved',fid)
  d=copy.deepcopy(f['definition']);d['startMode']='BUSINESS';(OUT/(fid+'-before.json')).write_text(json.dumps(f,ensure_ascii=False,indent=2),'utf8')
  if '--apply' in sys.argv:
   after=req('POST','/admin/flow-designs/'+fid+'/current-config',dict(version=f['version'],targetVersion=f['published_version'],activeVersion=f['published_version'],name=f['name'],definition=d));(OUT/(fid+'-after.json')).write_text(json.dumps(after,ensure_ascii=False,indent=2),'utf8');receipts.append(dict(kind='flow',id=fid,name=f['name'],startMode='BUSINESS',businessVersion=after['published_version']));print('UPDATED',f['name'],flush=True)
 if receipts:
  existing=json.loads(PUBLIC.read_text('utf8')) if PUBLIC.exists() else [];PUBLIC.write_text(json.dumps(existing+receipts,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
