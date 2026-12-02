"""Explicitly requested local demonstration for 2026-10-30. Never run at startup.
Uses audited APIs, keeps exact IDs, preserves existing business/configuration.
This retained demo is distinct from temporary acceptance fixtures.
"""
import json,sys,uuid
from pathlib import Path
from copy import deepcopy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call

RECEIPT=ROOT/'.local/employee-portal-demo-20261030.json'
state=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {'tag':'DEMO-20261030','purpose':'User-requested demonstration; retain until requested cleanup','objects':{},'requests':{}}
def persist():
 RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def req(method,path,body=None,session=None):
 r=call(session or admin,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:350]}')
 return r.json() if r.content else {}
def request_id(key):
 if key not in state['requests']:state['requests'][key]=str(uuid.uuid4());persist()
 return state['requests'][key]
def remember(key,kind,obj,**extra):
 state['objects'][key]={'id':obj['id'],'kind':kind,**extra};persist();return obj
def model(key,mid,data,session=None):
 old=state['objects'].get(key)
 if old:return req('GET','/models/'+mid+'/records/'+old['id'],session=session)
 version=req('GET','/models/'+mid,session=session)['version']
 r=req('POST','/models/'+mid+'/records',dict(schemaVersion=version,requestId=request_id(key),data=data,draft=False),session)
 return remember(key,'model_record',r,modelId=mid)
def crm(key,kind,name,data,customer=None,session=None):
 old=state['objects'].get(key)
 if old:return req('GET','/crm/records/'+kind+'/'+old['id'],session=session)
 r=req('POST','/crm/records/'+kind,dict(name=name+'（演示）',data=data,customerId=customer,securityLevel=0,requestId=request_id(key)),session)
 return remember(key,'crm_record',r,crmKind=kind)
def grant(resource):
 r=req('GET','/admin/access/resources/'+resource)['resource']
 req('PUT','/admin/access/resources/'+resource,{**r,'rules':[dict(subjectType='USER',subjectId=u,minLevel=0,maxLevel=100,includeDescendants=False) for u in ['admin','employee']]})

def content():
 audience=[dict(type='USER',id=u,descendants=False,minLevel=0,maxLevel=100) for u in ['admin','employee']]
 cat=state['objects'].get('notice-category')
 if not cat:cat=remember('notice-category','notice_category',req('POST','/admin/notice-categories',{'name':'演示 · 员工资讯'}))
 notices=[
  ('新工作台使用指南：待办、日程和常用服务都在这里','从员工首页查看自己的申请与日程，通过常用服务进入流程、文档、通讯录。主管在我的待办完成审批，员工可在我的申请查看进度。',True),
  ('PD 快充方案技术分享 · 从需求到样机验证','本条为技术分享演示资料：围绕 PD20W、65W GaN 方案，介绍需求确认、原理设计、样机调试和验证记录的协同方式。',False),
  ('研发样品交付与资料归档规范','演示要点：交付样品前确认版本、测试记录和客户要求；记录通过文档中心、流程与业务台账关联，保留完整处理痕迹。',False),
  ('10 月协同演示安排与操作提示','演示范围包括员工门户、申请审批、日程、客户基础资料和培训课程。示例企业、产品价格和单据均为虚构演示资料，不作为生产经营依据。',False)]
 for i,(title,body,pinned) in enumerate(notices):
  key='notice:'+str(i);old=state['objects'].get(key)
  if old:n=req('GET','/admin/notices/'+old['id'])
  else:n=remember(key,'notice',req('POST','/admin/notices',dict(title=title+'（演示）',categoryId=cat['id'],content=[dict(type='heading',text=title),dict(type='paragraph',text=body),dict(type='quote',text='演示资料 · DEMO-20261030。仅用于系统展示，不作为公司正式通知或制度。')],attachments=[],audience=audience,pinned=pinned,requireAck=False,publishAt=None,expiresAt=None)))
  if n['status']=='DRAFT':req('POST','/admin/notices/'+n['id']+'/publish',{'version':n['version']})
 dates=[('2026-10-29','17:00','17:30','演示准备：检查门户与审批路径','线上工作台'),('2026-10-30','09:30','10:00','员工工作台与协同系统演示','演示会议室'),('2026-10-30','10:30','11:15','PD20W 方案需求与样机评审','研发讨论区'),('2026-10-30','14:00','14:40','客户送样计划与交付协同','线上工作台')]
 for i,(date,start,end,title,location) in enumerate(dates):
  key='calendar:'+str(i)
  if key in state['objects']:continue
  r=req('POST','/calendar',dict(title=title+'（演示）',description='DEMO-20261030：虚构演示日程，仅供 admin 与 employee 体验账号展示。',location=location,startsAt=date+'T'+start+':00+08:00',endsAt=date+'T'+end+':00+08:00',allDay=False,participants=['employee'],remindMinutes=0,requestId=request_id(key),targetType=None))
  remember(key,'calendar',r)
 courses=[('PD 快充基础与方案选型','技术研发',2,'了解 PD 协议、电源拓扑与典型应用，演示培训课程的管理。'),('样机验证与可靠性测试','质量规范',1.5,'了解测试记录、版本追踪与交付质量，课程资料为演示用途。'),('企业协同系统快速入门','入职培训',1,'熟悉门户、申请审批、通讯录与资料管理的使用入口。')]
 for i,(title,kind,hours,objectives) in enumerate(courses):
  model('course:'+str(i),'hr_course',dict(title=title+'（演示）',kind=kind,trainer='演示讲师',hours=hours,objectives=objectives+' DEMO-20261030',status='可报名'))

def basics():
 names=[('星澜智能终端','智能硬件','深圳','PD20W 快充适配器方案'),('远川电子制造','电子制造','东莞','65W GaN 多口快充方案'),('景曜工业控制','工业控制','苏州','24V 工控辅助电源方案')]
 for i,(name,industry,region,need) in enumerate(names):
  c=crm('customer:'+str(i),'customers',name,dict(level='B 重点客户',industry=industry,region=region,contact='演示联系人 '+str(i+1),source='自主开发',tags='演示资料 / 电源方案',notes='DEMO-20261030。虚构企业，需求示例：'+need),session=employee)
  crm('opportunity:'+str(i),'opportunities',need,dict(amount=str([80000,180000,120000][i]),currency='CNY',expected_date='2026-12-15',need='演示商机，不是预测承诺或实际销售收入。'+need),customer=c['id'],session=employee)
 products=[('PD20W 单口快充参考方案','PD20W','20W / USB-C / PD3.0',12.8),('65W GaN 双口快充参考方案','GAN65W','65W / USB-C + USB-A',38.6),('24V 工控辅助电源参考方案','IND24V','24V / 2A / 隔离电源',26.5),('12V 适配器参考方案','ADP12V','12V / 3A / 36W',18.9)]
 for i,(name,sku,spec,price) in enumerate(products):
  crm('product:'+str(i),'products',name,dict(sku='DEMO-20261030-'+sku,category='演示 · 电源方案',specification=spec,unit='套',price=str(price),currency='CNY',tax_rate=13,notes='虚构方案与示例价格，非正式报价。DEMO-20261030'))

def approvals():
 # Dedicated demo releases avoid changing the company's configured HR approvers.
 cat=state['objects'].get('flow-category')
 if not cat:cat=remember('flow-category','engine_category',req('POST','/admin/engine-categories/flows',dict(name='演示体验',description='DEMO-20261030，仅用于演示，后续可按清单移除',sortOrder=990)))
 for source,mid,fid in [('hr_leave_approval','hr_leave','demo1030_leave'),('hr_overtime_approval','hr_overtime','demo1030_overtime')]:
  key='flow:'+fid
  if key not in state['objects']:
   original=req('GET','/admin/flow-designs/'+source);definition=deepcopy(original['definition'])
   for node in definition['nodes']:node['approver']=dict(type='USER',id='admin',includeDescendants=False)
   f=req('POST','/admin/flow-designs',dict(id=fid,name=original['name']+'（演示）',categoryId=cat['id'],definition=definition));remember(key,'workflow_design',f)
  else:f=req('GET','/admin/flow-designs/'+fid)
  if not f['published_version']:f=req('POST','/admin/flow-designs/'+fid+'/publish',{'version':f['version']})
  if not state.get('grant:'+fid):grant('flow:'+fid+':start');state['grant:'+fid]=True;persist()
 person=dict(id='employee',label='体验员工')
 records=[('申请年假 · 工作已交接','hr_leave','demo1030_leave',dict(kind='年假',start='2026-11-02',end='2026-11-02',hours=8,reason='演示：完成工作交接后申请年假。'),False),('样机验证调班 · 请假申请','hr_leave','demo1030_leave',dict(kind='事假',start='2026-11-03',end='2026-11-03',hours=4,reason='演示：个人事项申请，相关工作安排已经交接。'),False),('PD20W 样机验证 · 加班申请','hr_overtime','demo1030_overtime',dict(kind='工作日',start='2026-10-30',end='2026-10-30',hours=2,reason='演示：按计划完成样机负载与温升验证。'),False),('已办示例 · 年假申请','hr_leave','demo1030_leave',dict(kind='年假',start='2026-10-30',end='2026-10-30',hours=4,reason='演示：展示审批通过后的已办记录。'),True)]
 for i,(title,mid,fid,data,complete) in enumerate(records):
  r=model('request:'+str(i),mid,dict(title=title+'（演示）',person=person,**data),employee);key='run:'+str(i)
  if key not in state['objects']:
   run=req('POST','/flows/runs',dict(workflowId=fid,workflowVersion=1,recordId=r['id'],recordVersion=r['version'],requestId=request_id(key)),employee);remember(key,'workflow_run',run,recordId=r['id'])
  if complete and not state.get('approved:'+key):
   run=req('GET','/flows/runs/'+state['objects'][key]['id'])
   if run['status']=='PENDING':req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='演示审批通过，用于展示已办与流程留痕。',patch={}))
   state['approved:'+key]=True;persist()

def portal():
 if state.get('portalPublished'):return
 current=req('GET','/portal/layout');old=req('GET','/admin/portals/'+current['id'])
 if 'portalBefore' not in state:state['portalBefore']=deepcopy(old);persist()
 assert old['version']==state['portalBefore']['version'],'Portal edited concurrently; preserve and review first'
 c=deepcopy(old['configuration']);c.update(layoutStyle='workplace',columns=12,gap=18,padding=0,maxWidth=1600,background='#f4f6fa',pages=[dict(id='main',title='工作首页')],banner=dict(visible=True,showGreeting=True,title='让每一项工作，有序向前。',subtitle='待办、日程与业务服务，在这里连接。把时间留给真正重要的事。',eyebrow='XINHUACHAO / 数字工作空间',note='连接人员 · 连接业务 · 连接每一天',backgroundStart='#193d79',backgroundEnd='#3a77d1',textColor='#ffffff',decoration='circuit'))
 menus=req('GET','/admin/menus')
 def menu(key):return next(m['id'] for m in menus if m['pageKey']==key)
 keys=['start','tasks','documents','calendar','model:hr_leave','model:fin_expense','model:pay_slip','model:hr_course']
 def widget(id,type,title,span,height=0,**extra):return dict(id=id,type=type,title=title,span=span,pageId='main',desktopVisible=True,mobileVisible=True,mobileOrder=0,showHeader=True,height=height,tone='card',audience=[],menuIds=[],**extra)
 c['widgets']=[widget('overview','metrics','工作概览',12),widget('services','apps','常用服务',12),widget('mywork','work','我的工作',8,380),widget('schedule','calendar','日程安排',4,380),widget('announcements','notices','公司公告',8,345),widget('learning','records','学习与成长',4,345,sourceId='hr_course')]
 c['widgets'][1]['menuIds']=[menu(k) for k in keys]
 c['widgets'][1]['appearance']=dict(appsLayout='strip',shortcutOrder='selected',menuIcons={menu(k):v for k,v in {'model:hr_leave':'calendar','model:fin_expense':'receipt','model:pay_slip':'wallet','model:hr_course':'graduation'}.items()})
 c['widgets'][3]['appearance']=dict(calendarStyle='agenda')
 for i,w in enumerate(c['widgets']):w['mobileOrder']=i
 saved=req('PUT','/admin/portals/'+current['id'],dict(version=old['version'],configuration=c))
 # Record the saved draft before publication so an interruption remains reviewable.
 state['portalSavedVersion']=saved['version'];persist()
 published=req('POST','/admin/portals/'+current['id']+'/publish',dict(version=saved['version']))
 state['portalPublished']={'id':current['id'],'publishedVersion':published['publishedVersion'],'version':published['version']};persist()

if __name__=='__main__':
 admin=login('admin');employee=login('employee')
 content();print('Announcements, schedules and learning data ready.',flush=True)
 basics();print('Customer, product and opportunity examples ready.',flush=True)
 approvals();print('Approval demo records ready.',flush=True)
 portal();state['status']='READY';persist()
 print('Retained demo ready:',len(state['objects']),'objects. Exact receipt:',RECEIPT,flush=True)
