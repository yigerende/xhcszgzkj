"""Reviewed, additive configuration of marketing handoffs and complete CRM approvals.
Never alters business records or resets administrator configuration.
"""
import json
from copy import deepcopy
import configure_research as b
from application_config import ref,relation

def grant(resource,roles):
 key='additive:'+resource+':'+','.join(sorted(roles))
 if key in b.state:return
 old=b.request('GET','/admin/access/resources/'+resource);r=old['resource'];rules=old['rules']
 for role in roles:
  if not any(x['subjectType']=='ROLE' and x['subjectId']==role for x in rules):rules.append(b.role_rule(role))
 b.request('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=rules));b.state[key]=True;b.persist()
def main():
 b.a=b.login('admin');b.UPGRADE=True
 research_path=b.ROOT/'.local/research-configuration-receipt.json';research=json.loads(research_path.read_text('utf-8'))
 b.RECEIPT=b.ROOT/'.local/marketing-connections-receipt.json';b.state=json.loads(b.RECEIPT.read_text('utf-8')) if b.RECEIPT.exists() else {}
 if b.state.get('status')=='INSTALLED':print('Marketing connections already installed; preserve administrator changes.');return
 if not b.state.get('researchLinked'):
  old=b.request('GET','/admin/models/rd_request');expected=research.get('models:rd_request');key='models:rd_request'
  if key not in b.state:
   if b.fingerprint(old['schema'])!=expected:raise RuntimeError('R&D request has user edits; preserve and review the additive handoff')
   b.state[key]=expected;b.persist()
  schema=deepcopy(old['schema'])
  if not any(f['key']=='demand' for f in schema['fields']):schema['fields'].insert(1,ref('demand','客户需求来源','mk_demand'))
  schema['workspace'].update(entryReference='demand',entryMappings={k:k for k in ['title','customer','manager','priority','power','protocol','plan_start','plan_end','requirements','attachments']})
  if not any(x['id']=='projects' for x in schema['workspace'].get('relations',[])):schema['workspace'].setdefault('relations',[]).append(relation('projects','已生成研发项目','rd_project','request',['title','status','manager','plan_end'],False))
  if not any(x.get('reference')=='demand' for x in schema.get('constraints',[])):schema.setdefault('constraints',[]).append(dict(type='REFERENCE_FIELDS',reference='demand',mappings={'customer':'customer'},message='研发立项客户须与客户需求一致。'))
  ready=b.install_definition('models',dict(id='rd_request',name=old['name'],description=old['description'],schema=schema),old['category_id'])
  flow=b.request('GET','/admin/flow-designs/rd_initiation');d=deepcopy(flow['definition']);b.state.setdefault('flow-designs:rd_initiation',research.get('flow-designs:rd_initiation'));b.persist()
  action=next(x for x in b.request('GET','/admin/business-actions?modelId=rd_request&modelVersion=1') if x['id']=='rd_create_project');action_id='rd_create_project_mk';definition=deepcopy(action['definition'])
  for step in definition['steps']:step['targetVersion']=b.request('GET','/admin/models/'+step['targetModel'])['published_version']
  existing=next((x for x in b.request('GET','/admin/business-actions?modelId=rd_request&modelVersion='+str(ready['published_version'])) if x['id']==action_id),None)
  if existing is None:existing=b.request('POST','/admin/business-actions',dict(id=action_id,name='立项通过 · 创建项目与选定任务',modelId='rd_request',modelVersion=ready['published_version'],definition=definition))
  if b.fingerprint(existing['definition'])!=b.fingerprint(definition):raise RuntimeError('Project creation action differs; administrator edits preserved')
  if not existing['published_version']:existing=b.request('POST','/admin/business-actions/'+action_id+'/publish',{'version':existing['version']})
  d['modelVersion']=ready['published_version']
  for n in [d.get('application',{}),d.get('archive',{}),*d['nodes']]:
   if n:n.setdefault('fields',{})['demand']='EDIT' if n.get('id')=='napplication' else 'READ'
   for hooks in n.get('hooks',{}).values():
    for hook in hooks:
     if hook['id']=='rd_create_project':hook.update(id=action_id,version=existing['published_version'])
  flowready=b.install_definition('flow-designs',dict(id='rd_initiation',name=flow['name'],definition=d),flow['category_id'])
  grant('action:'+action_id+':execute',['RD_MANAGER','ADMIN'])
  research['models:rd_request']=b.fingerprint(schema);research['modelVersions']['rd_request']=ready['published_version'];research['flow-designs:rd_initiation']=b.fingerprint(d);research_path.write_text(json.dumps(research,ensure_ascii=False,indent=2),'utf-8')
  b.state['researchLinked']=dict(modelVersion=ready['published_version'],workflowVersion=flowready['published_version']);b.persist()
 # Current-user scope remains the default. Model and menu permissions stay separate.
 for perm in ['model:rd_request:read','model:rd_request:create','model:rd_request:edit','model:rd_project:read','flow:rd_initiation:start']:
  grant(perm,['MK_SALES','MK_MANAGER'])
 for k,v in research.items():
  if k.startswith('scope:rd_project:read:PERSON_FIELD:'):grant(v,['MK_SALES','MK_MANAGER'])
  if k.startswith('scope:rd_project:read:ALL:') or k.startswith('scope:rd_request:read:ALL:'):grant(v,['MK_MANAGER'])
 for key in ['root','initiation','projects']:grant(research['menus'][key],['MK_SALES','MK_MANAGER'])
 for p in ['crm:scope:all:read']:grant(p,['MK_MANAGER','MK_EXECUTIVE'])
 for k in ['customers','contacts','opportunities','products','activities','quotes','samples','contracts','orders','payments','receivables','invoices','registrations']:
  grant('crm:'+k+':read',['MK_SALES','MK_MANAGER','MK_ENGINEER','MK_QUALITY','MK_LOGISTICS','MK_EXECUTIVE'])
 # Complete transaction forms retain older model releases and running workflows.
 snapshot=b.request('POST','/admin/crm/approval-model');sv=snapshot['version'];schema=b.request('GET','/admin/models/crm_approval/versions/'+str(sv))['schema']
 trade=next(r for r in b.request('GET','/admin/crm/configs') if r['key']=='trade');bindings=trade['data']['workflows'];changed=False
 for kind in trade['data']['approvalKinds']:
  fid='mk_trade_'+kind
  if bindings.get(kind) and bindings[kind]!=fid:
   # Existing admin workflows are never silently replaced; clone their definition and keep node layout.
   origin=b.request('GET','/admin/flow-designs/'+bindings[kind]);d=deepcopy(origin['definition']);d['modelVersion']=sv;name=origin['name']+' · 完整快照';category=origin['category_id']
   for n in [d.get('application',{}),d.get('archive',{}),*d['nodes']]:
    if n:n['fields']={f['key']:'READ' for f in schema['fields']}
  else:
   name={'quotes':'报价','samples':'送样','contracts':'合同','orders':'订单','invoices':'开票','registrations':'报备'}[kind]+'交易审批'
   category=b.category('flows','营销交易审批');d=dict(modelId='crm_approval',modelVersion=sv,nodes=[dict(id='n_review',name='交易审核',condition=None,approver=dict(type='ROLE',id='MK_MANAGER',includeDescendants=False),approverPolicy=dict(self='EXCLUDE'),fields={f['key']:'READ' for f in schema['fields']},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  ready=b.install_definition('flow-designs',dict(id=fid,name=name,definition=d),category);grant('flow:'+fid+':start',['ADMIN','MK_SALES','MK_MANAGER']);bindings[kind]=fid;changed=True
 if changed:b.request('PUT','/admin/crm/configs/trade',dict(version=trade['version'],data=trade['data']))
 receipt=json.loads((b.ROOT/'.local/application-marketing-collaboration-receipt.json').read_text('utf-8'));root=receipt['menus']['root'];key='workspaceMenu'
 if key not in b.state:
  p=receipt['portal:营销业务工作台'];menu=b.request('POST','/admin/menus',dict(name='业务员工作台',kind='SIDE_MENU',parentId=root,pageKey='portal:'+p,icon='monitor',sortOrder=0,enabled=True,minLevel=0,description='后台配置营销门户'))
  b.state[key]=menu['id'];b.persist()
 grant(b.state[key],['ADMIN','MK_SALES','MK_MANAGER'])
 b.state['status']='INSTALLED';b.persist();print('Marketing connections configured; no external integration or sample data.')
if __name__=='__main__':main()
