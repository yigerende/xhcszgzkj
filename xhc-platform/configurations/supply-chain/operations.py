"""Reviewable business policy only; all execution lives in generic engines."""
import re
from application_config import *

def enhance(app):
 models={m['id']:m for m in app.data['models']}
 for m in models.values():
  m['schema']['serialization']=dict(group='supply_operations',field='title')
  for link in m['schema'].get('presentation',{}).get('dataLinks',[]):link['source']['version']=2
 def guard(mid,reference,approved=False,states=None):
  models[mid]['schema']['constraints'].append(dict(type='REFERENCE_GUARD',reference=reference,approved=approved,message='请先完成来源审批及前置办理。',**(dict(stateField='status',states=states) if states else {})))
 def limit(mid,reference,field,source,rows=None,targetRows=None,mappings=None):
  models[mid]['schema']['constraints'].append(dict(type='REFERENCE_LIMIT',reference=reference,field=field,source=source,mappings=mappings or {},message='分批累计数量不能超过来源可执行数量。',**({'rows':rows} if rows else {}),**({'targetRows':targetRows} if targetRows else {})))
 def entry(mid,reference,mappings):
  models[mid]['schema']['workspace'].update(entryReference=reference,entryMappings=mappings)
 def consistency(mid,reference,mappings):
  if mappings:models[mid]['schema']['constraints'].append(dict(type='REFERENCE_FIELDS',reference=reference,mappings={v:k for k,v in mappings.items()},message='物料、批次和组织等应与来源单据一致。'))
 def required(mid,field):next(f for f in models[mid]['schema']['fields'] if f['key']==field)['required']=True
 for mid,reference in [('sc_shortage','plan'),('sc_request','plan'),('sc_rfq','request'),('sc_order','request'),('sc_order','comparison'),('sc_delivery','order'),('sc_arrival','order'),('sc_concession','inspection'),('sc_receipt','inspection'),('sc_issue','request'),('sc_transfer_task','transfer'),('sc_disposal_task','disposal')]:guard(mid,reference,True)
 for mid,key in [('sc_order','request'),('sc_rfq','request')]:required(mid,key)
 guard('sc_inspection','arrival',states=['待检验','已移交检验'])
 guard('sc_return','source',states=['已实物交接','待金蝶确认'])
 guard('sc_purchase_return','source',states=['已移交检验'])
 guard('sc_adjustment','count',states=['已完成'])
 limit('sc_order','request','quantity','quantity','items','items',{'material':'material','unit':'unit'})
 limit('sc_arrival','order','received','quantity','items',mappings={'material':'material'})
 limit('sc_inspection','arrival','received','received')
 limit('sc_concession','inspection','quantity','rejected')
 limit('sc_receipt','inspection','quantity','accepted')
 limit('sc_issue','request','quantity','quantity','items',mappings={'material':'material'})
 limit('sc_return','source','quantity','quantity')
 limit('sc_purchase_return','source','quantity','received')
 limit('sc_transfer_task','transfer','sent','quantity')
 limit('sc_disposal_task','disposal','quantity','quantity')
 for state in ['已接收核对','待金蝶确认']:
  models['sc_transfer_task']['schema']['constraints'].append(dict(type='FIELD_COMPARE',left='received',right='sent',op='LE',when={'field':'status','value':state},message='接收数量不能超过发出数量，差异须保留说明。'))
 models['sc_transfer_task']['schema']['constraints'] += [rng('sent',.000001),rng('received')]
 models['sc_concession']['schema']['constraints'].append(rng('quantity',.000001))
 models['sc_disposal_task']['schema']['constraints'].append(rng('quantity',.000001))
 models['sc_transfer']['schema']['constraints'].append(dict(type='FIELD_COMPARE',left='from_warehouse',right='to_warehouse',op='NE',message='调出仓库与调入仓库不能相同。'))
 for mid,reference,mappings in [
  ('sc_request','plan',dict(project='project',required_date='required_date',items='items')),
  ('sc_order','request',dict(supplier='supplier',currency='currency',items='items')),
  ('sc_rfq','request',{}),('sc_delivery','order',dict(supplier='supplier')),
  ('sc_arrival','order',dict(supplier='supplier')),
  ('sc_inspection','arrival',dict(material='material',batch='batch',received='received')),
  ('sc_concession','inspection',dict(material='material',quantity='rejected')),
  ('sc_receipt','inspection',dict(material='material',batch='batch',quantity='accepted')),
  ('sc_issue','request',dict(warehouse='warehouse',recipient='owner')),
  ('sc_return','source',dict(material='material',warehouse='warehouse',batch='batch',quantity='quantity')),
  ('sc_purchase_return','source',dict(material='material',warehouse='warehouse',batch='batch',quantity='received')),
  ('sc_transfer_task','transfer',dict(material='material',sent='quantity')),
  ('sc_adjustment','count',dict(warehouse='warehouse')),
  ('sc_disposal','aging',dict(material='material',warehouse='warehouse',batch='batch',quantity='quantity',currency='currency')),
  ('sc_disposal_task','disposal',dict(material='material',quantity='quantity',currency='currency'))]:entry(mid,reference,mappings)
 for mid,reference,mappings in [
  ('sc_inspection','arrival',dict(material='material',batch='batch')),
  ('sc_receipt','inspection',dict(material='material',batch='batch')),
  ('sc_receipt','location',dict(warehouse='warehouse')),
  ('sc_issue','location',dict(warehouse='warehouse')),
  ('sc_concession','inspection',dict(material='material')),
  ('sc_return','source',dict(material='material',warehouse='warehouse',batch='batch')),
  ('sc_purchase_return','source',dict(material='material',warehouse='warehouse',batch='batch')),
  ('sc_adjustment','count',dict(warehouse='warehouse')),
  ('sc_disposal','aging',dict(material='material',warehouse='warehouse',batch='batch')),
  ('sc_disposal_task','disposal',dict(material='material',currency='currency'))]:consistency(mid,reference,mappings)
 # Employee requests contain operational quantities only. Commercial prices stay in purchasing records.
 for mid in ['sc_plan','sc_request','sc_issue_request']:
  m=models[mid];m['readRoles']=sorted(set(m['readRoles']+['EMPLOYEE']))
  for f in m['schema']['fields']:
   if f['type']=='subtable':f['config']['fields']=[x for x in f['config']['fields'] if x['key'] not in ['unit_price','tax']]
 for m in models.values():
  for f in m['schema']['fields']:
   if f['type']=='subtable' and f['key']=='items' and any(x['key']=='unit' for x in f['config']['fields']):next(x for x in f['config']['fields'] if x['key']=='unit')['required']=True
  m['financialFields']+= [f['key'] for f in m['schema']['fields'] if f['type']=='subtable' and any(x['type']=='money' or x['key']=='tax' for x in f['config']['fields'])]
 for mid in ['sc_material','sc_warehouse']:
  models[mid]['readRoles']=sorted(set(models[mid]['readRoles']+['EMPLOYEE']));models[mid]['readAllRoles']=sorted(set(models[mid]['readAllRoles']+['EMPLOYEE']))
 # Finite policy thresholds come from approved inventory policies when a real source is imported.
 stock=models['sc_stock']['schema'];thresholds=['safety_qty','max_qty','slow_days','expiry_days']
 for key,label in zip(thresholds,['安全库存阈值','最高库存阈值','无消耗天数阈值','临期天数阈值']):stock['fields'].append(num(key,label))
 stock['recordSources']=[dict(id='approved_policy',name='按物料仓库读取已批准库存策略',modelId='sc_policy',version=2,mode='ONE',empty='ERROR',requireAll=True,conditions=[dict(field='material',op='EQ',source='material'),dict(field='warehouse',op='EQ',source='warehouse'),dict(field='$approval',op='EQ',value='APPROVED')],mappings=[dict(target=k,field=k,op='VALUE') for k in thresholds])]
 def alert(id,name,conditions,roles,aggregate=None):return dict(id=id,name=name,enabled=True,pendingSource='金蝶云星空库存来源',conditions=conditions,roles=roles,asOfField='as_of',maxAgeDays=2,**({'aggregate':aggregate} if aggregate else {}))
 groups=['material','warehouse','stock_owner','quality','as_of']
 stock['alerts']=[
  alert('safety','安全库存不足',[dict(field='quality',op='EQ',value='合格'),dict(field='available',op='LT',compareField='safety_qty')],['SC_PLANNER','SC_BUYER','SC_MANAGER'],dict(field='available',groupBy=groups)),
  alert('overstock','库存超过上限',[dict(field='quantity',op='GT',compareField='max_qty')],['SC_PLANNER','SC_MANAGER'],dict(field='quantity',groupBy=groups)),
  alert('slow','长期无消耗',[dict(field='quantity',op='GT',value=0),dict(field='last_issue',op='DAYS_AFTER',compareField='slow_days')],['SC_PLANNER','SC_STOREKEEPER','SC_MANAGER']),
  alert('expiring','批次临期',[dict(field='quantity',op='GT',value=0),dict(field='expiry',op='DAYS_BEFORE',compareField='expiry_days')],['SC_STOREKEEPER','SC_QUALITY','SC_MANAGER']),
  alert('expired','批次已过期',[dict(field='quantity',op='GT',value=0),dict(field='expiry',op='DAYS_AFTER',value=1)],['SC_STOREKEEPER','SC_QUALITY','SC_MANAGER'])]
 models['sc_aging']['schema']['alerts']=[alert('stagnant','呆滞库存待评估',[dict(field='risk',op='EQ',value='呆滞'),dict(field='quantity',op='GT',value=0)],['SC_PLANNER','SC_MANAGER','SC_FINANCE'])]
 # Add an optional stock source so stale/expiry alerts can initiate the same disposal approval.
 disposal=models['sc_disposal']['schema'];disposal['fields'].insert(2,ref('stock','库存风险来源','sc_stock'))
 disposal['workspace'].update(entryReference='stock',entryMappings=dict(material='material',warehouse='warehouse',batch='batch',quantity='quantity',currency='currency'))
 consistency('sc_disposal','stock',dict(material='material',warehouse='warehouse',batch='batch'))
 models['sc_aging']['schema']['workspace']['relations']=[relation('disposals','处置审批','sc_disposal','aging',['material','quantity','method','status'])]
 models['sc_stock']['schema']['workspace']['relations']=[relation('disposals','处置审批','sc_disposal','stock',['material','quantity','method','status'])]
 # Physical execution is final locally; ERP confirmation is a future, separately authorized integration.
 for mid in ['sc_receipt','sc_issue','sc_transfer_task','sc_disposal_task']:
  app.lock(models[mid],['待金蝶确认'])
 # Every upgraded immutable model release has its own business actions and approval snapshots.
 renamed={}
 for action in app.data['actions']:
  version=4 if action['modelId'] in ['sc_receipt','sc_issue'] else 3 if action['modelId'] in ['sc_transfer_task','sc_disposal_task'] else 2
  old=action['id'];new=re.sub(r'_m\d+$','',old)+'_m'+str(version);renamed[old]=new;action['id']=new
 for m in models.values():
  for c in m['schema']['constraints']:
   for rule in c.get('rules',[]):
    key=rule.get('permission','').removeprefix('action:').removesuffix(':execute')
    if key in renamed:rule['permission']='action:'+renamed[key]+':execute'
 for flow in app.data['flows']:
  mid=flow['definition']['modelId'];reviewer=flow['definition']['nodes'][0]['approver']['id']
  for key in ['writeRoles','editAllRoles']:
   if reviewer not in models[mid][key]:models[mid][key].append(reviewer)
  for action in app.data['actions']:
   if action['modelId']==mid and reviewer not in action['roles']:action['roles'].append(reviewer)
  current=models[flow['definition']['modelId']]['schema']
  for node in flow['definition']['nodes']:
   for f in current['fields']:
    if f['type']!='section':node['fields'].setdefault(f['key'],'READ')
   for hooks in node.get('hooks',{}).values():
    for hook in hooks:hook['id']=renamed.get(hook['id'],hook['id'])
