"""Data-only helpers for portable applications. No runtime business-ID branches."""
from copy import deepcopy

def field(key,label,kind='text',required=False,options=None,**kw):
 return dict(key=key,label=label,type=kind,required=required,width=kw.pop('width',1),options=options or [],**kw)
def ref(key,label,target,source='MODEL',required=False):return field(key,label,'reference',required,config=dict(source=source,target=target))
def num(key,label,required=False):return field(key,label,'number',required)
def money(key,label,required=False):return field(key,label,'money',required)
def person(key,label,required=False):return field(key,label,'person',required)
def date(key,label,required=False):return field(key,label,'date',required)
def select(key,label,options,required=False):return field(key,label,'select',required,options)
def table(key,label,fields,required=False):return field(key,label,'subtable',required,width=3,config=dict(fields=fields))
def fixed(value):return dict(value=value)
def source(key):return dict(source=key)
def view(id,name,columns,**kw):return dict(id=id,name=name,type=kw.pop('type','LIST'),columns=columns,**kw)
def relation(id,title,model,field,columns,create=True):return dict(id=id,title=title,model=model,field=field,columns=columns,create=create)
def metric(id,label,field=None,**kw):return dict(id=id,label=label,source='SELF',op='SUM' if field else 'COUNT',**({'field':field} if field else {}),**kw)
def match(reference,source,target):return dict(type='REFERENCE_MATCH',reference=reference,source=source,target=target,message='关联记录与当前单据不一致，请核对来源。')
def rng(field,min=0,max=1000000000):return dict(type='RANGE',field=field,min=min,max=max,message='数值超出允许范围，请核对。')

class Application:
 def __init__(self,id,name,roles):self.data=dict(id=id,name=name,roles=roles,models=[],actions=[],flows=[],menus=[],portals=[])
 def model(self,id,name,group,fields,columns,icon='ledger',states=None,read=None,write=None,source_system=None,notice='',**kw):
  roles=['ADMIN',*self.data['roles']];read=read or roles;write=write or read
  fs=[field('title',name+'名称',required=True,width=3),*deepcopy(fields)]
  if states:fs.append(select('status','办理状态',states,True))
  schema=dict(titleField='title',columns=3,fields=fs,view=dict(columns=[dict(field=k,width=160) for k in columns],filters=[f['key'] for f in fs if f['type']=='select'][:5],sort='updated_at',direction='DESC'),constraints=[],presentation=dict(columns=3,density='comfortable',horizontalPadding=32,mobileHorizontalPadding=16,rules=[]))
  w=dict(eyebrow=self.data['name'],subtitle=notice or '单据、进度与责任统一管理',createLabel='新增'+name,views=[view('main','全部记录',columns)],relations=[],metrics=[],summaryFields=columns[:6],appearance=dict(icon=icon,accent='blue',density='comfortable',secondaryFields=[],showCounts=True,columnStyles=[]))
  if states:
   w.update(statusField='status');schema['presentation']['rules'].append(dict(id='initial_state',conditions=[dict(field='status',op='EMPTY')],effects=[dict(type='SET',field='status',value=states[0])]))
   w['appearance']['columnStyles']=[dict(field='status',width=150,tones={v:('teal' if i==len(states)-1 else 'amber' if '异常' in v or '退' in v else 'blue') for i,v in enumerate(states)})]
  if any(f['key']=='owner' for f in fs):w['ownerField']='owner';w['views'].append(view('mine','我负责的',columns,userField='owner'))
  w['metrics']=[metric('total','记录总数',icon=icon,unit='条'),metric('open','当前办理',icon='clipboard',unit='条',**({'filters':{'status':states[0]}} if states else {}))]
  if source_system:
   w['sourceNotice']=source_system+'为基础数据权威，当前未对接。此台账不生成模拟数据，不作为实时可用库存或财务入账依据。'
   schema['constraints'].append(dict(type='CREATION_ACTION',actions=['external_source_import'],hookOnly=True,message='外部来源尚未接通，请在集成配置完成后导入经核对的数据。'))
   w['metrics']=[metric('source','来源数据',icon=icon,unit='条',pendingSource=source_system)]
  elif notice:w['sourceNotice']=notice
  schema['workspace']=w
  item=dict(id=id,name=name,description='后台菜单、权限、流程、建模与门户配置应用。',group=group,schema=schema,readRoles=read,writeRoles=write,**kw)
  self.data['models'].append(item);return item
 def action(self,item,suffix,name,patch,from_states=None,to=None,roles=None,placement='DETAIL'):
  id=item['id']+'_'+suffix
  d=dict(type='SET_FIELDS',placement=placement,fields=patch,confirm='确认'+name+'？')
  if from_states:d.update(conditions=[dict(field='status',op='EQ',value=x) for x in from_states],match='ANY')
  a=dict(id=id,name=name,modelId=item['id'],modelVersion=1,definition=d,roles=roles or item['writeRoles']);self.data['actions'].append(a)
  if to:
   checks=item['schema']['constraints'];transition=next((c for c in checks if c['type']=='TRANSITION'),None)
   if transition is None:
    first=next(f for f in item['schema']['fields'] if f['key']=='status')['options'][0]
    transition=dict(type='TRANSITION',actionOnly=True,field='status',initial=first,rules=[],message='状态必须通过已授权的办理按钮或审批动作推进。');checks.append(transition)
   for state in from_states or []:transition['rules'].append(dict(**{'from':state},to=to,permission='action:'+id+':execute'))
  return id
 def flow(self,item,role,status=None):
  hook=None
  if status:
   initial=next(f for f in item['schema']['fields'] if f['key']=='status')['options'][0]
   hook=self.action(item,'approved','审批通过',{'status':fixed(status)},[initial],status,placement='HOOK')
  node=dict(id='n_review',name='业务审批',approver=dict(type='ROLE',id=role,includeDescendants=False),approverPolicy=dict(self='ALLOW'),fields={f['key']:'READ' for f in item['schema']['fields'] if f['type']!='section'},condition=None,before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
  if hook:node['hooks']={'after':[dict(id=hook,version=1)]};node['fields']['status']='EDIT'
  fid=item['id']+'_approval';self.data['flows'].append(dict(id=fid,name=item['name']+'审批',group=item['group'],definition=dict(modelId=item['id'],modelVersion=1,nodes=[node],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS']),roles=item['writeRoles']))
  item['schema']['workspace']['workflowId']=fid;return fid
 def chain(self,item,states,roles=None):
  for i,(before,after) in enumerate(zip(states,states[1:]),1):self.action(item,'step'+str(i),'转为'+after,{'status':fixed(after)},[before],after,roles)
 def lock(self,item,states):item['schema']['constraints'].append(dict(type='IMMUTABLE_AFTER',field='status',values=states,except_=[],message='已完成记录不能直接修改，请通过变更或冲销流程处理。'));item['schema']['constraints'][-1]['except']=item['schema']['constraints'][-1].pop('except_')
