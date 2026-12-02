"""User-authorized retained local demo. Explicit execution only; resumable exact-ID receipt.

Business records, approvals and calculated outputs use audited application APIs.
Seven disconnected ERP master/snapshot tables use a narrowly allowlisted, audited
local fixture transaction; no connector, authorization or formal schema is changed.
"""
import sys,json,uuid,copy,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'));sys.path.insert(0,str(ROOT/'scripts'))
from smoke import login,call,client
from cleanup_test_data import sql,rows,tx,lit
TAG='DEMO-SYSTEM-20261030';GROUP=TAG+'演示工资组'
FILE=ROOT/'.local/system-demo-20261030.json'
OUT=ROOT/'docs/verification/system-demo';OUT.mkdir(parents=True,exist_ok=True)
state=json.loads(FILE.read_text('utf-8')) if FILE.exists() else {'tag':TAG,'retain':True,'objects':{},'requests':{},'operations':{},'externalConnected':False}
SCHEMA_FILE=ROOT/'.local/system-demo-schemas.json'
schemas=json.loads(SCHEMA_FILE.read_text('utf-8')) if SCHEMA_FILE.exists() else {}
admin=None;sessions={}
def persist():FILE.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def rid(key):
 if key not in state['requests']:state['requests'][key]=str(uuid.uuid4());persist()
 return state['requests'][key]
def req(method,path,body=None,session=None):
 r=call(session or admin,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=200:raise RuntimeError(f'{method} {path} {r.status_code} {r.text[:650]}')
 return r.json() if r.content else {}
def remember(key,kind,obj,**extra):
 state['objects'][key]={'id':obj.get('id') or obj.get('username'),'kind':kind,**extra};persist();return obj
def ref(r):return {'id':r['id'],'label':r.get('data',{}).get('title') or r.get('name') or r.get('title') or r['id'],**({'revision':r['published_revision'] or r['revision']} if 'editor_kind' in r else {})}
def person(name='manager'):
 u=state['objects']['user:'+name];return {'id':u['id'],'label':u['label']}
def org(name='研发中心'):return {'id':state['objects']['org:'+name]['id'],'label':'演示 · '+name}
def old(key):
 v=state['objects'].get(key)
 if not v:return None
 if v['kind']=='model_record':return req('GET','/models/'+v['modelId']+'/records/'+v['id'])
 if v['kind']=='crm_record':return req('GET','/crm/records/'+v['crmKind']+'/'+v['id'])
 if v['kind']=='document':return req('GET','/documents/'+v['id'])
 return v
def defaults(mid,data):
 data=copy.deepcopy(data);sc=schemas[mid]['schema']
 for f in sc['fields']:
  k=f['key']
  if k in data or f.get('calculation'):continue
  if f['type'] in ['number','money']:data[k]=1 if f.get('required') else 0
  elif f.get('required') and f['type']=='select':data[k]=f['options'][0]
  elif f.get('required') and f['type']=='person':data[k]=person()
  elif f.get('required') and f['type']=='department':data[k]=org()
  elif f.get('required') and f['type']=='date':data[k]='2026-10-30'
  elif f.get('required') and f['type'] in ['text','textarea']:data[k]='2026-10' if k=='period' else TAG+' · '+f['label']+'演示'
 for c in sc.get('constraints',[]):
  if c['type']=='TRANSITION' and c.get('initial') and c['field'] not in data:data[c['field']]=c['initial']
 data['title']='【演示】'+data.get('title',schemas[mid]['name']) if not data.get('title','').startswith('【演示】') else data['title']
 for f in sc['fields']:
  if f['key'] in ['notes','note','basis','evidence'] and f['type'] in ['text','textarea']:
   data[f['key']]=data.get(f['key'],'')+' '+TAG+'：虚构演示资料，不作为生产经营依据。'
 return data
def model(key,mid,data,session=None,draft=False):
 if key in state['objects']:return old(key)
 data=defaults(mid,data)
 r=req('POST','/models/'+mid+'/records',{'schemaVersion':schemas[mid]['version'],'requestId':rid(key),'data':data,'draft':draft},session)
 remember(key,'model_record',r,modelId=mid);print('Created',mid,key,flush=True);return r
def update(mid,r,data,session=None):
 r=req('GET','/models/'+mid+'/records/'+r['id'],session=session)
 return req('PUT','/models/'+mid+'/records/'+r['id'],{'version':r['version'],'data':{**r['data'],**data},'draft':False},session)
def action(key,mid,r,action_id,session=None):
 if key in state['operations']:return state['operations'][key]
 r=req('GET','/models/'+mid+'/records/'+r['id'],session=session)
 actions=req('GET','/models/'+mid+'/records/'+r['id']+'/actions',session=session)
 ac=next(a for a in actions if a['id']==action_id or a['id'].startswith(action_id))
 result=req('POST','/models/'+mid+'/records/'+r['id']+'/actions/'+ac['id'],{'actionVersion':ac['version'],'recordVersion':r['version'],'requestId':rid(key)},session)
 state['operations'][key]=result;persist();return result
def approve(key,mid,r,fid=None,complete=True,session=None,reviewer='manager'):
 if key not in state['objects']:
  r=req('GET','/models/'+mid+'/records/'+r['id'],session=session)
  fs=req('GET',f'/flows/catalog?modelId={mid}&modelVersion={r["schema_version"]}',session=session)
  f=next(x for x in fs if x['id']==fid) if fid else next(x for x in fs if not x['id'].startswith('demo'))
  run=req('POST','/flows/runs',{'workflowId':f['id'],'workflowVersion':f['version'],'workflowRevision':f.get('revision'),'recordId':r['id'],'recordVersion':r['version'],'requestId':rid(key)},session)
  remember(key,'workflow_run',run,modelId=mid,recordId=r['id'])
 if complete and not state['operations'].get(key+':approved'):
  for _ in range(6):
   status=req('GET','/flows/runs/'+state['objects'][key]['id'],session=session)
   if status['status']!='PENDING':break
   d=req('GET','/flows/runs/'+state['objects'][key]['id'],session=sessions[reviewer])
   if d['status']!='PENDING':break
   req('POST','/flows/runs/'+d['id']+'/decision',{'version':d['version'],'recordVersion':d['recordVersion'],'taskId':d['taskId'],'decision':'APPROVE','comment':TAG+' 虚构演示审批，不是实际经营授权。','patch':{}},sessions[reviewer])
  assert req('GET','/flows/runs/'+state['objects'][key]['id'],session=session)['status']=='APPROVED',key
  state['operations'][key+':approved']=True;persist()
 return req('GET','/models/'+mid+'/records/'+r['id'],session=session)
def crm(key,kind,name,data,customer=None):
 if key in state['objects']:return old(key)
 r=req('POST','/crm/records/'+kind,{'requestId':rid(key),'name':'【演示】'+name,'securityLevel':0,'customerId':customer['id'] if customer else None,'data':{**data,'notes':TAG+' 虚构演示'}})
 return remember(key,'crm_record',r,crmKind=kind)
def master(key,mid,data):
 if key in state['objects']:return old(key)
 allowed={'sc_material','sc_supplier','sc_warehouse','sc_location','sc_stock','sc_batch','sc_aging'}
 assert mid in allowed and sql('SELECT current_database()||\':\'||inet_server_port()')=='xhc_enterprise:15432'
 data=defaults(mid,data);id=str(uuid.uuid5(uuid.NAMESPACE_URL,TAG+':'+key));request=rid(key)
 body=f"INSERT INTO model_record(id,model_id,schema_version,owner,owner_org,data,request_key) VALUES ({lit(id)}::uuid,{lit(mid)},{schemas[mid]['version']},'admin','company',{lit(json.dumps(data,ensure_ascii=False))}::jsonb,{lit(request)}::uuid) ON CONFLICT(id) DO NOTHING;\n"
 details=json.dumps({'batch':TAG,'synthetic':True,'externalConnected':False,'modelId':mid,'recordId':id,'authorizedBy':'user-request-2026-10-30','purpose':'全系统演示数据，非金蝶同步'},ensure_ascii=False)
 body+=f"INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,stage,outcome,trust,actor_type,source,request_id,details) VALUES('system:demo-seed','maintenance:demo-seed',{lit(id)},'config','演示数据','登记用户授权的虚构来源样本','model-record','SYSTEM','SUCCESS','server_confirmed','SYSTEM','system',{lit(request)}::uuid,{lit(details)}::jsonb);"
 tx(body);r=req('GET','/models/'+mid+'/records/'+id);remember(key,'model_record',r,modelId=mid,syntheticMaster=True);return r
def setup():
 global admin
 admin=login('admin')
 if not schemas:
  for m in req('GET','/admin/models'):
   if m.get('published_version'):schemas[m['id']]=req('GET','/models/'+m['id'])
  SCHEMA_FILE.write_text(json.dumps(schemas,ensure_ascii=False,indent=2),'utf-8')
 depts=['演示业务公司','营销中心','研发中心','供应链中心','财务中心','人事中心']
 for dep in depts:
  k='org:'+dep
  if k not in state['objects']:
   d=req('POST','/admin/org',{'name':'演示 · '+dep,'parentId':'company' if dep==depts[0] else state['objects']['org:'+depts[0]]['id']})
   remember(k,'org',d)
 roles={r['code'] for r in req('GET','/admin/roles')}
 people=[('manager','林知远','研发中心',['MK_MANAGER','RD_MANAGER','SC_MANAGER','HR_REVIEW','PAYROLL_REVIEW']),('sales','陈星禾','营销中心',['MK_SALES','RD_SALES']),('engineer','周砚秋','研发中心',['RD_MEMBER','MK_ENGINEER']),('buyer','许青禾','供应链中心',['SC_BUYER']),('store','陆明川','供应链中心',['SC_STOREKEEPER','MK_LOGISTICS']),('quality','沈若宁','供应链中心',['SC_QUALITY','MK_QUALITY']),('hr','叶安宁','人事中心',['HR_OPERATOR','TRAINING_MANAGER']),('finance','苏映川','财务中心',['PAYROLL_OPERATOR','PAYROLL_CASHIER','SC_FINANCE'])]
 for code,name,dept,grants in people:
  uname='demo_'+code;k='user:'+code
  if k not in state['objects']:
   req('POST','/admin/users',{'username':uname,'displayName':name+'（演示）','orgId':org(dept)['id'],'securityLevel':100,'roles':['EMPLOYEE']+[g for g in grants if g in roles],'positions':[],'password':'admin'})
   remember(k,'user',{'username':uname},label=name+'（演示）',department=dept)
  s=client();csrf=call(s,'GET','/api/auth/csrf').json();rr=call(s,'POST','/api/auth/login',data={'username':uname,'password':'admin'},headers={csrf['headerName']:csrf['token']});rr.raise_for_status();csrf=call(s,'GET','/api/auth/csrf').json();s.headers[csrf['headerName']]=csrf['token'];sessions[code]=s
 print('Demo organization and accounts ready.',flush=True)
def content():
 if 'file:evidence' not in state['objects']:
  r=call(admin,'POST','/api/files',files={'file':('演示业务凭据.txt',(TAG+'\n虚构演示：样机验证、费用凭据与交付记录。不是实际合同、票据或质检报告。').encode('utf-8'),'text/plain')});r.raise_for_status();f=r.json();remember('file:evidence','file',f);state['evidence']=f;persist()
 cats=req('GET','/documents/categories')['items']
 for i,(cat,title,body) in enumerate([('技术研发','PD20W 样机验证记录','输入90–264Vac；输出5V/3A、9V/2.22A。检查空载功耗、满载温升、效率与保护恢复。测试结果为演示。'),('产品资料','65W GaN 方案规格说明','双USB-C快充参考方案，支持PD3.0/PPS。记录功率分配、器件选型、结构尺寸与版本。'),('业务文件','客户需求与送样跟进纪要','星澜终端需求：PD20W适配器；样机数量10套；先验证温升和兼容性，再确认量产计划。'),('公司制度','新人入职与培训指引','演示制度：完成员工档案、劳动合同、培训报名和安全学习；真实政策请以公司正式制度为准。'),('操作手册','采购入库扫码操作指南','先核对到货与检验单，扫码选择物料/批次/库位，记录上架和复核；金蝶未接入时不得视为库存已过账。')]):
  key='document:'+str(i)
  if key not in state['objects']:
   d=req('POST','/documents/native',{'categoryId':next(c['id'] for c in cats if c['name']==cat),'title':'【演示】'+title,'requestId':rid(key)});remember(key,'document',d)
  d=old(key);path='/documents/'+d['id']
  if not state['operations'].get(key):
   req('PUT',path+'/presence',{'clientId':'system-demo'})
   st=req('GET',path+'/native')
   if st['revision']==1:req('POST',path+'/native/steps',{'epoch':st['epoch'],'stepVersion':st['stepVersion'],'clientId':'system-demo','requestId':rid(key+':body'),'steps':[{'stepType':'replace','from':1,'to':1,'slice':{'content':[{'type':'text','text':TAG+' · '+body}]}}]})
   d=req('GET',path);d=req('PUT',path+'/scope',{'version':d['version'],'audience':[{'type':'ALL','id':'*','minLevel':0,'maxLevel':100,'descendants':False}],'editors':[{'type':'USER','id':'admin','minLevel':0,'maxLevel':100,'descendants':False}],'downloaders':[{'type':'ALL','id':'*','minLevel':0,'maxLevel':100,'descendants':False}]})
   req('POST',path+'/publish',{'version':d['version']});state['operations'][key]=True;persist()
 print('Native documents and evidence ready.',flush=True)
def crm_data():
 names=['星澜智能终端','远川电子制造','景曜工业控制','云栖车载科技']
 products=['PD20W快充方案','65W GaN双口方案','24V工控电源方案','车载100W参考方案']
 for i in range(4):
  c=crm('customer:'+str(i),'customers',names[i],{'level':['A 战略客户','B 重点客户','B 重点客户','C 普通客户'][i],'industry':['智能硬件','电子制造','工业控制','汽车电子'][i],'region':['深圳','东莞','苏州','杭州'][i],'contact':'演示联系人'+str(i+1),'source':'自主开发','tags':'电源方案 / 演示'})
  p=crm('product:'+str(i),'products',products[i],{'sku':TAG+'-P'+str(i),'unit':'套','price':[12.8,38.6,26.5,48][i],'currency':'CNY','tax_rate':13,'category':'电源参考方案','specification':products[i]})
  crm('contact:'+str(i),'contacts','技术联系人'+str(i+1),{'position':'研发负责人','email':'demo'+str(i)+'@example.invalid'},c)
  crm('opportunity:'+str(i),'opportunities',products[i]+'量产导入',{'amount':[128000,386000,265000,480000][i],'currency':'CNY','expected_date':'2026-12-15','probability':[80,60,40,30][i],'need':'完成样机验证、温升测试和小批量试产；'+TAG},c)
  crm('activity:'+str(i),'activities','样机评审与客户跟进',{'method':'拜访','due_date':'2026-11-02','result':'客户已收到技术资料，下一步确认样机验证计划。'},c)
  trade={'currency':'CNY','valid_until':'2026-12-31','items':[{'product':p['id'],'quantity':1000*(i+1),'price':[12.8,38.6,26.5,48][i],'discount':0,'tax':13}]}
  for kind in ['quotes','orders']:crm(kind+':'+str(i),kind,products[i]+('报价' if kind=='quotes' else '订单'),{k:v for k,v in trade.items() if kind=='quotes' or k!='valid_until'},c)
  crm('contract:'+str(i),'contracts',products[i]+'合作协议',{'amount':100000*(i+1),'currency':'CNY'},c)
  receivable=crm('receivable:'+str(i),'receivables','第'+str(i+1)+'批样机应收',{'amount':20000*(i+1),'currency':'CNY','due_date':'2026-11-15'},c)
  crm('payment:'+str(i),'payments','演示回款登记',{'receivable':receivable['id'],'amount':5000*(i+1),'currency':'CNY','paid_date':'2026-10-30'},c)
  crm('invoice:'+str(i),'invoices','演示开票申请',{'amount':10000*(i+1),'currency':'CNY','title':names[i]+'（演示）'},c)
  crm('sample:'+str(i),'samples',products[i]+'样机送测',{'product':p['id'],'quantity':10},c)
  crm('service:'+str(i),'service',products[i]+'技术支持',{'type':'技术支持','priority':'高' if i==0 else '中','issue':'温升优化与PD协议兼容性验证'},c)
  crm('lead:'+str(i),'leads','新客户线索'+str(i+1),{'company':'演示客户'+str(i+1),'source':'行业展会'})
 for i in range(2):
  crm('campaign:'+str(i),'campaigns',['电源技术交流会','快充方案线上推广'][i],{'channel':['展会','线上'][i],'budget':20000})
  p=crm('partner:'+str(i),'partners','演示渠道伙伴'+str(i+1),{'type':'经销商'})
  crm('registration:'+str(i),'registrations','快充项目渠道报备',{'partner':p['id'],'protect_until':'2026-12-31','requirement':'演示渠道客户项目保护'},old('customer:'+str(i)))
 print('All 17 CRM objects populated.',flush=True)

def marketing_research():
 for i,name in enumerate(['PD20W快充平台','65W GaN双口快充','24V工控辅助电源']):
  c=old('customer:'+str(i));p=old('product:'+str(i));op=old('opportunity:'+str(i));suffix=str(i)
  demand=model('demand:'+suffix,'mk_demand',{'title':name+'客户需求','opportunity':ref(op),'customer':ref(c),'owner':{'id':'admin','label':'平台管理员'},'manager':person(),'priority':'加急插单' if i==1 else '正常项目','plan_start':'2026-10-12','plan_end':'2026-11-20','power':['20W','65W','48W'][i],'protocol':'PD3.0 / PPS' if i<2 else '隔离AC-DC','requirements':'效率、温升、EMI和保护功能验证；'+TAG,'attachments':[state['evidence']]})
  demand=approve('flow:demand:'+suffix,'mk_demand',demand)
  tasknames=['原理图','Layout','制样','首次调试','技术资料报告']
  selected=[{'name':'【演示】'+name+' · '+t,'task_type':t,'assignee':person('engineer'),'reviewer':person(),'plan_start':'2026-10-15','plan_end':'2026-11-'+str(5+j).zfill(2),'estimated_hours':[8,12,8,16,4][j],'acceptance':'提交'+t+'交付物并核对版本、温升与兼容性要求。'} for j,t in enumerate(tasknames)]
  request=model('rd-request:'+suffix,'rd_request',{'title':name+'立项','demand':ref(demand),'customer':ref(c),'manager':person(),'priority':'加急插单' if i==1 else '正常项目','urgent_reason':'演示客户计划调整，需协调研发资源' if i==1 else '', 'power':['20W','65W','48W'][i],'protocol':'PD3.0 / PPS','plan_start':'2026-10-12','plan_end':'2026-11-20','requirements':demand['data']['requirements'],'selected_tasks':selected,'attachments':[state['evidence']]})
  approve('flow:rd:'+suffix,'rd_request',request,'rd_initiation')
  project_id=rows("SELECT id FROM model_record WHERE model_id='rd_project' AND data->'request'->>'id'="+lit(request['id']))[0]['id']
  project=req('GET','/models/rd_project/records/'+project_id);remember('project:'+suffix,'model_record',project,modelId='rd_project')
  tasks=rows("SELECT id FROM model_record WHERE model_id='rd_task' AND data->'project'->>'id'="+lit(project_id)+" ORDER BY created_at,id")
  for j,t in enumerate(tasks):
   task=req('GET','/models/rd_task/records/'+t['id']);remember('task:'+suffix+':'+str(j),'model_record',task,modelId='rd_task')
   if j<3:
    action('task-ready:'+t['id'],'rd_task',task,'rd_task_ready')
    action('task-start:'+t['id'],'rd_task',task,'rd_task_start')
    for day in [26,28,30]:
     h=model('hours:'+t['id']+':'+str(day),'rd_hours',{'title':name+' '+task['data']['task_type']+'工作记录','project':ref(project),'task':ref(task),'person':person('engineer'),'work_date':f'2026-10-{day}','hours':2+j,'work_note':'完成器件参数核对与样机验证，相关结果见演示技术文档。','status':'待确认'})
     if day!=30:action('hours-confirm:'+h['id'],'rd_hours',h,'rd_hours_confirm_v2')
   if j==0:
    model('delivery:'+suffix,'rd_delivery',{'title':name+'阶段交付','project':ref(project),'task':ref(task),'document':ref(old('document:0')),'revision_note':'演示R1 · 图纸与验证记录已归档','submitted_by':person('engineer'),'delivered_on':'2026-10-30','attachments':[state['evidence']]})
  model('change:'+suffix,'rd_change',{'title':name+'温升优化','project':ref(project),'change_type':'技术风险','owner':person('engineer'),'status':['待处理','处理中','待复核'][i],'due_date':'2026-11-05','description':'演示：满载壳温需要优化，评估磁性器件与散热路径。','resolution':'安排对比试验和版本复核。'})
  for mid,data in [('rd_revenue',{'customer':ref(c),'amount_type':'销售收入','amount':50000*(i+1),'attribution':'演示销售归属，不是金蝶真实同步'}),('rd_labor_cost',{'person':person('engineer'),'confirmed_hours':24,'allocated_cost':2400,'allocation_basis':'演示每小时100元，待实际工资和工时核对'}),('rd_attendance',{'person':person('engineer'),'work_date':'2026-10-30','attendance_hours':8})]:
   fields={f['key'] for f in schemas[mid]['schema']['fields']};d={'title':name+'模拟来源','project':ref(project),'source_doc':TAG+'-'+mid+suffix,'source_line':'1','source_revision':'DEMO-1','period':'2026-10','currency':'CNY','tax_basis':'不适用','sync_state':'待接入',**data};d={k:v for k,v in d.items() if k in fields};model(mid+':'+suffix,mid,d)
  sample=model('mk-sample:'+suffix,'mk_sample',{'title':name+'送样申请','demand':ref(demand),'customer':ref(c),'project':ref(project),'product':ref(p),'owner':{'id':'admin','label':'平台管理员'},'manager':person('engineer'),'quantity':10,'plan_end':'2026-11-10','requirements':'演示送样：PD兼容性与温升试验','attachments':[state['evidence']]})
  sample=approve('flow:sample:'+suffix,'mk_sample',sample)
  task=model('sample-task:'+suffix,'mk_sample_task',{'title':name+'制样任务','sample':ref(sample),'customer':ref(c),'product':ref(p),'owner':{'id':'admin','label':'平台管理员'},'assignee':person('engineer'),'quantity':10,'plan_end':'2026-11-05','requirements':'按照确认版本制作10套样机。'})
  if i==2:continue
  action('sample-start:'+suffix,'mk_sample_task',task,'mk_sample_task_start')
  if 'sample-finish:'+suffix not in state['operations']:task=update('mk_sample_task',task,{'completion':'演示样机制样完成，电气与外观核对通过','hours':8,'attachments':[state['evidence']]})
  action('sample-finish:'+suffix,'mk_sample_task',task,'mk_sample_task_finish')
  check=model('sample-check:'+suffix,'mk_sample_check',{'title':name+'样品质检','task':ref(task),'sample':ref(sample),'sales_owner':{'id':'admin','label':'平台管理员'},'owner':person('quality'),'quantity':10,'accepted':8,'rejected':2,'checked_on':'2026-10-30','result_note':'演示：8套合格，2套温升需要优化','attachments':[state['evidence']]})
  action('sample-checked:'+suffix,'mk_sample_check',check,'mk_sample_check_step')
  ship=model('shipping:'+suffix,'mk_shipping',{'title':name+'寄样交付','inspection':ref(check),'sample':ref(sample),'sales_owner':{'id':'admin','label':'平台管理员'},'owner':person('store'),'quantity':8,'recipient':'演示技术联系人','address':'演示地址，不用于真实寄送','carrier':'演示物流','tracking':TAG+'-'+suffix,'plan_end':'2026-11-05','attachments':[state['evidence']]})
  action('shipping-sent:'+suffix,'mk_shipping',ship,'mk_shipping_send')
  fb=model('feedback:'+suffix,'mk_feedback',{'title':name+'客户验证反馈','shipment':ref(ship),'sample':ref(sample),'owner':{'id':'admin','label':'平台管理员'},'feedback_date':'2026-10-30','result':'需要改版' if i==0 else '验收通过','content':'演示：优化散热布局后再复验' if i==0 else '演示：样机电气参数验证通过','attachments':[state['evidence']]})
  action('feedback-confirmed:'+suffix,'mk_feedback',fb,'mk_feedback_step')
  if i==0:model('rework:0','mk_rework',{'title':name+'第二版送样','feedback':ref(fb),'sample':ref(sample),'demand':ref(demand),'customer':ref(c),'product':ref(p),'owner':{'id':'admin','label':'平台管理员'},'manager':person('engineer'),'quantity':5,'plan_end':'2026-11-20','requirements':'调整热设计、增加满载温升试验，重新送样。'})
 for i,period in enumerate(['2026-10','2026-Q4']):
  model('sales-target:'+str(i),'mk_person_target',{'title':period+'个人销售目标','owner':{'id':'admin','label':'平台管理员'},'period':period,'currency':'CNY','order_target':1000000,'receipt_target':300000})
  model('department-target:'+str(i),'mk_department_target',{'title':period+'营销部门目标','department':org('营销中心'),'period':period,'currency':'CNY','order_target':1500000,'receipt_target':500000})
 print('Research and marketing connected examples ready.',flush=True)

def people_finance():
 people=['sales','engineer','store','buyer','quality','hr','finance','manager']
 for i,u in enumerate(people):
  pn=person(u);dept=org(state['objects']['user:'+u]['department'])
  profile=model('profile:'+u,'hr_profile',{'title':pn['label']+'员工档案','person':pn,'employee_no':'DEMO-'+u.upper(),'department':dept,'position':['销售工程师','电源研发工程师','仓库管理员','采购专员','质量工程师','人事专员','财务专员','研发经理'][i],'employment':'试用' if u=='buyer' else '正式','status':'在职','join_date':'2026-10-01','probation_end':'2026-12-31','contract_end':'2029-09-30','education':'本科','skills':'演示：电源方案研发与业务协同','group':GROUP if i<3 else TAG+'其他组'})
  model('contract-hr:'+u,'hr_contract',{'title':pn['label']+'劳动合同','person':pn,'contract_no':TAG+'-'+u,'start':'2026-10-01','end':'2029-09-30','attachments':[state['evidence']]})
  model('attendance:'+u,'hr_attendance_month',{'title':pn['label']+'10月考勤汇总','person':pn,'period':'2026-10','scheduled_days':22,'actual_days':21 if i==1 else 22,'absence_hours':0,'leave_hours':8 if i==1 else 0,'ot_work':4,'source':'人工核对','status':'已确认','evidence':'演示考勤样本，不是飞书导入。'})
  model('performance:'+u,'hr_performance',{'title':pn['label']+'10月绩效','person':pn,'period':'2026-10','targets':[{'target':'计划交付','weight':60,'score':90,'evidence':'完成阶段计划（演示）'},{'target':'质量与协同','weight':40,'score':95,'evidence':'资料及时归档（演示）'}]})
  if i<3:
   model('standard:'+u,'pay_standard',{'title':pn['label']+'薪酬标准','person':pn,'department':dept,'group':GROUP,'effective_from':'2026-10-01','status':'启用','base':[8000,12000,6500][i],'post':1000,'allowance':300,'social_self':650,'fund_self':500,'social_company':1400,'fund_company':500,'exemption':5000,'special_deduct':1000,'policy_basis':'虚构演示参数，非公司实际工资或已确认税务政策。'})
 for i,mid in enumerate(['hr_onboarding','hr_probation','hr_transfer','hr_offboarding']):
  u=['hr','buyer','quality','finance'][i];r=model(mid+':0',mid,{'title':person(u)['label']+schemas[mid]['name'],'profile':ref(old('profile:'+u)),'person':person(u),'effective_date':'2026-11-15','department':org(state['objects']['user:'+u]['department']),'position':'演示岗位','reason':'演示申请：用于展示人事办理与审批，当前先保留待办。','handover':[{'item':'资料与工作事项核对','owner':person('hr'),'done':False,'note':'演示办理清单，待审批后办理'}]})
  approve('flow:'+mid,mid,r,complete=False)
 for i,mid in enumerate(['hr_leave','hr_overtime','hr_attendance_fix']):
  r=model(mid+':0',mid,{'title':schemas[mid]['name']+' · 研发安排','person':person('engineer'),'start':'2026-10-30','end':'2026-10-30','hours':[4,2,1][i],'reason':'演示：研发安排、样机测试及考勤核对。'})
  approve('flow:'+mid,mid,r,complete=i==1)
 for i,(title,kind) in enumerate([('电源EMI与安规基础','技术研发'),('客户需求澄清与报价','销售技能'),('仓库扫码与批次追溯','质量规范')]):
  course=model('course:'+str(i),'hr_course',{'title':title,'kind':kind,'trainer':'演示讲师','hours':2+i,'objectives':'掌握'+title+'的关键流程与质量要求','status':'可报名','materials':[state['evidence']]})
  plan=model('training:'+str(i),'hr_training_plan',{'title':title+'培训班','course':ref(course),'start':'2026-10-30','end':'2026-10-30','owner':person('hr'),'capacity':15,'budget':1500,'status':['已结课','报名中','筹备中'][i],'location':'演示培训室'})
  for u in ['engineer','sales']:
   model('training-record:'+str(i)+u,'hr_training_record',{'title':person(u)['label']+' · '+title,'plan':ref(plan),'person':person(u),'attended_hours':2+i if i==0 else 0,'score':92 if i==0 else 0,'status':'已通过' if i==0 else '待签到','certificate':TAG+'-'+str(i)+u if i==0 else ''})
 for i in range(3):
  r=model('expense:'+str(i),'fin_expense',{'title':['客户拜访差旅','研发打样辅料','技术培训支出'][i],'person':person(['sales','engineer','hr'][i]),'kind':['差旅','研发','培训'][i],'expense_date':'2026-10-30','amount':[1280,860,1500][i],'project':ref(old('project:0')),'reason':'虚构演示费用，不是真实报销。','attachments':[state['evidence']]})
  approve('flow:expense:'+str(i),'fin_expense',r,complete=i==0)
  for mid in ['fin_receivable','fin_payable']:
   model(mid+':'+str(i),mid,{'title':['PD20W样机款','GaN项目器件款','工控方案交付款'][i],'counterparty':old('customer:'+str(i))['name'] if mid=='fin_receivable' else '演示供应商'+str(i+1),'document_no':TAG+'-'+mid+str(i),'period':'2026-10','amount':50000*(i+1),'settled':20000*(i+1),'due_date':'2026-11-15','status':['已核对','待核对','异常'][i],'source':'人工核对'})
 batch=model('pay-batch:10','pay_batch',{'title':'2026年10月演示工资核算','period':'2026-10','group':GROUP,'payment_date':'2026-11-05','basis':'演示员工10月入职，模拟工资与税务参数；不发起银行支付。'})
 receipt=action('pay-generate:10','pay_batch',batch,'pay_generate_v2')
 for calc_id in receipt['created']['drafts']['ids']:
  calc=req('GET','/models/pay_calculation/records/'+calc_id);u=calc['data']['person']['id'];remember('calculation:'+u,'model_record',calc,modelId='pay_calculation')
  if not state['operations'].get('flow:calculation:'+u+':approved'):calc=update('pay_calculation',calc,{'policy_check':'已核对','prior_basis':'演示首期：10月入职，无此前本公司工资。虚构参数仅供展示。','performance':600,'bonus':200})
  approve('flow:calculation:'+u,'pay_calculation',calc)
  result_id=rows("SELECT id FROM model_record WHERE model_id='pay_result' AND data->'calculation'->>'id'="+lit(calc_id))[0]['id'];result=req('GET','/models/pay_result/records/'+result_id);remember('result:'+u,'model_record',result,modelId='pay_result')
  payment=model('pay-payment:'+u,'pay_payment',{'title':calc['data']['person']['label']+'10月模拟发放','result':ref(result),'person':result['data']['person'],'period':'2026-10','amount':result['data']['net'],'paid_on':'2026-10-30','method':'银行转账','bank_reference':TAG+'-SIMULATED-'+u,'attachments':[state['evidence']],'note':'仅演示凭证，未进行银行打款。'})
  approve('flow:payment:'+u,'pay_payment',payment)
  slip_id=rows("SELECT id FROM model_record WHERE model_id='pay_slip' AND data->'person'->>'id'="+lit(u)+" AND data->>'period'='2026-10'")[0]['id'];remember('slip:'+u,'model_record',{'id':slip_id},modelId='pay_slip')
  if u=='demo_engineer':
   pc=model('project-cost:0','pay_project_cost',{'title':'PD20W研发人工分摊','person':result['data']['person'],'period':'2026-10','result':ref(result),'project':ref(old('project:0')),'confirmed_hours':18,'allocation_hours':176,'source_cost':result['data']['company_cost'],'basis':'演示按确认工时18小时/总工时176小时分摊，来源为本批模拟工资。'})
   approve('flow:project-cost','pay_project_cost',pc)
   adj=model('pay-adjustment:0','pay_adjustment',{'title':'研发补贴差额补发','person':result['data']['person'],'period':'2026-10','group':GROUP,'original':ref(result),'amount':300,'kind':'补发','reason':'演示差额调整','apply_mode':'下一期工资','apply_period':'2026-11'})
   approve('flow:pay-adjustment','pay_adjustment',adj,complete=False)
 action('pay-refresh:10','pay_batch',batch,'pay_refresh_v2');action('pay-close:10','pay_batch',batch,'pay_close_v2')
 model('pay-batch:11','pay_batch',{'title':'2026年11月演示工资准备','period':'2026-11','group':GROUP,'payment_date':'2026-12-05','basis':'下一期演示批次，保留核算中状态。'})
 print('HR, training, payroll and finance examples ready.',flush=True)

def supply():
 for i,name in enumerate(['原料仓','研发样品仓']):
  wh=master('warehouse:'+str(i),'sc_warehouse',{'title':name,'code':TAG+'-WH'+str(i),'organization':'演示业务公司','category':['原料仓','研发仓'][i],'keeper':person('store'),'source_id':TAG+'-WH'+str(i)})
  master('location:'+str(i),'sc_location',{'title':name+' A01货架','warehouse':ref(wh),'code':TAG+'-LOC'+str(i),'zone':'A区','rack':'A01','environment':'防潮、防静电','source_id':TAG+'-LOC'+str(i)})
  master('supplier:'+str(i),'sc_supplier',{'title':['星禾半导体（虚构）','远星电子元件（虚构）'][i],'code':TAG+'-SUP'+str(i),'category':['授权代理','加工厂'][i],'contact':'演示供应商联系人','work_email':'supplier'+str(i)+'@example.invalid','payment_terms':'月结30天（演示）','source_id':TAG+'-SUP'+str(i)})
 names=['PD协议控制IC','650V功率MOS','400V电解电容','高频变压器','PD20W样机PCB','低损耗功率MOS']
 for i,name in enumerate(names):
  mat=master('material:'+str(i),'sc_material',{'title':name,'code':TAG+'-MAT'+str(i),'manufacturer':'演示品牌','mpn':'DEMO-PART-'+str(i),'package':['QFN','TO-252','径向','EE19','双层','TO-252'][i],'specification':['PD3.0/PPS','650V 0.6Ω','400V 22μF','20W反激','FR4 1.6mm','650V 0.45Ω'][i],'unit':'个','category':['控制 IC','MOS 管','电容','磁性器件','PCB','MOS 管'][i],'voltage':'按演示规格','moq':100,'lead_days':14,'shelf_days':365,'lifecycle':'停产预警' if i==1 else '量产','compliance':'演示 RoHS 资料待核对','source_id':TAG+'-MAT'+str(i),'source_date':'2026-10-30'})
  wh=old('warehouse:'+str(i%2));loc=old('location:'+str(i%2));sup=old('supplier:'+str(i%2));batch=TAG+'-LOT'+str(i)
  master('batch:'+str(i),'sc_batch',{'title':name+'追溯批次','material':ref(mat),'batch':batch,'supplier':ref(sup),'origin_doc':TAG+'-SIMULATED','origin_line':str(i+1),'manufactured':'2026-01-01','received':'2026-03-01','expiry':'2026-11-15' if i==2 else '2027-01-01','msl':'1','source_id':TAG+'-LOT'+str(i)})
  master('stock:'+str(i),'sc_stock',{'title':name+'模拟库存','material':ref(mat),'warehouse':ref(wh),'location':ref(loc),'batch':batch,'stock_owner':'演示业务公司','quality':'合格','quantity':[1200,600,80,250,100,480][i],'reserved':20,'available':[1180,580,60,230,80,460][i],'value':[9600,2100,560,2000,800,1800][i],'currency':'CNY','first_receipt':'2026-03-01','last_issue':'2026-03-05' if i==1 else '2026-10-28','expiry':'2026-11-15' if i==2 else '2027-01-01','as_of':'2026-10-30','source_id':TAG+'-STOCK'+str(i),'safety_qty':100,'max_qty':1000,'slow_days':180,'expiry_days':30})
  master('aging:'+str(i),'sc_aging',{'title':name+'库龄分析','material':ref(mat),'warehouse':ref(wh),'batch':batch,'quantity':[1200,600,80,250,100,480][i],'value':[9600,2100,560,2000,800,1800][i],'currency':'CNY','age_days':[20,240,243,105,5,45][i],'idle_days':[2,239,30,100,2,35][i],'age_band':['0–30天','181–365天','181–365天','91–180天','0–30天','31–90天'][i],'risk':['正常','呆滞','临期','慢动销','正常','正常'][i],'as_of':'2026-10-30','basis':'演示快照，不是金蝶同步'})
 for i in range(3):
  k=str(i);mat=old('material:'+k);sup=old('supplier:'+str(i%2));wh=old('warehouse:0');loc=old('location:0');project=old('project:'+k);batch=TAG+'-BUYLOT'+k
  line={'material':ref(mat),'quantity':100,'unit':'个','required_date':'2026-11-05','purpose':'研发打样与备货'}
  policy=model('policy:'+k,'sc_policy',{'title':names[i]+'备货策略','material':ref(mat),'warehouse':ref(wh),'safety_qty':100,'min_qty':100,'max_qty':1000,'moq':100,'lead_days':14,'slow_days':180,'expiry_days':30,'age_basis':'按批次实际入库日','owner':person('buyer'),'rationale':'研发打样周期与历史演示需求'})
  approve('flow:policy:'+k,'sc_policy',policy,complete=i==0)
  plan=model('plan:'+k,'sc_plan',{'title':names[i]+'研发物料计划','project':ref(project),'customer':ref(old('customer:'+k)),'owner':person('engineer'),'required_date':'2026-11-05','priority':'研发插单' if i==1 else '正常','items':[line],'basis':'演示BOM R1'})
  plan=approve('flow:plan:'+k,'sc_plan',plan)
  shortage=model('shortage:'+k,'sc_shortage',{'title':names[i]+'补料缺口','plan':ref(plan),'material':ref(mat),'project':ref(project),'demand':100,'verified_available':60,'on_order':0,'shortage_qty':40,'required_date':'2026-11-05','owner':person('buyer'),'priority':'紧急' if i==1 else '正常','evidence':'人工核对演示库存，不作为实际采购依据','resolution':'补购40个并跟踪交期'})
  action('shortage-confirm:'+k,'sc_shortage',shortage,'sc_shortage_step1')
  purchase=model('purchase:'+k,'sc_request',{'title':names[i]+'研发采购申请','plan':ref(plan),'project':ref(project),'owner':person('engineer'),'purchase_type':'研发样品','required_date':'2026-11-05','supplier':ref(sup),'currency':'CNY','items':[line],'reason':'样机验证和小批量试产','attachments':[state['evidence']]})
  purchase=approve('flow:purchase:'+k,'sc_request',purchase)
  rfq=model('rfq:'+k,'sc_rfq',{'title':names[i]+'多方询价','request':ref(purchase),'material':ref(mat),'owner':person('buyer'),'deadline':'2026-11-03','offers':[{'supplier':ref(old('supplier:'+str(j))),'unit_price':3.2+j*.3,'tax':13,'currency':'CNY','moq':100,'lead_days':7+j*3,'valid_until':'2026-11-30','payment_terms':'月结30天','channel':'演示报价'} for j in range(2)]})
  action('rfq-start:'+k,'sc_rfq',rfq,'sc_rfq_step1');action('rfq-received:'+k,'sc_rfq',rfq,'sc_rfq_step2')
  comparison=model('comparison:'+k,'sc_comparison',{'title':names[i]+'比价定点','rfq':ref(rfq),'supplier':ref(sup),'owner':person('buyer'),'selected_price':3.2,'currency':'CNY','comparison':'综合交期、质量和价格选择，虚构演示。'})
  comparison=approve('flow:comparison:'+k,'sc_comparison',comparison)
  order=model('purchase-order:'+k,'sc_order',{'title':names[i]+'采购订单','request':ref(purchase),'comparison':ref(comparison),'supplier':ref(sup),'owner':person('buyer'),'currency':'CNY','expected_date':'2026-11-05','payment_terms':'月结30天','delivery_terms':'演示收货地址','items':[{**line,'unit_price':3.2,'tax':13}]})
  order=approve('flow:order:'+k,'sc_order',order)
  delivery=model('purchase-delivery:'+k,'sc_delivery',{'title':names[i]+'交期跟踪','order':ref(order),'supplier':ref(sup),'material':ref(mat),'owner':person('buyer'),'ordered':100,'promised_date':'2026-11-05','risk':'演示：部分物料交期需要关注','followup':'采购与供应商核对预计到货计划'})
  action('delivery-confirm:'+k,'sc_delivery',delivery,'sc_delivery_step1')
  arrival=model('arrival:'+k,'sc_arrival',{'title':names[i]+'首批到货','order':ref(order),'supplier':ref(sup),'warehouse':ref(wh),'material':ref(mat),'batch':batch,'received':60,'arrival_date':'2026-10-30','owner':person('store')})
  action('arrival-handover:'+k,'sc_arrival',arrival,'sc_arrival_step1')
  inspection=model('inspection:'+k,'sc_inspection',{'title':names[i]+'来料检验','arrival':ref(arrival),'material':ref(mat),'batch':batch,'owner':person('quality'),'inspection_date':'2026-10-30','received':60,'accepted':55,'rejected':5,'result':'合格','attachments':[state['evidence']]})
  inspection=approve('flow:inspection:'+k,'sc_inspection',inspection)
  receipt=model('receipt:'+k,'sc_receipt',{'title':names[i]+'入库上架','inspection':ref(inspection),'material':ref(mat),'warehouse':ref(wh),'location':ref(loc),'batch':batch,'quantity':55,'operation_date':'2026-10-30','owner':person('store'),'scan_material':mat['data']['code'],'scan_location':loc['data']['code']})
  if i<2:
   action('receipt-shelved:'+k,'sc_receipt',receipt,'sc_receipt_step1');action('receipt-checked:'+k,'sc_receipt',receipt,'sc_receipt_step2')
  concession=model('concession:'+k,'sc_concession',{'title':names[i]+'不合格品处理','inspection':ref(inspection),'material':ref(mat),'quantity':5,'decision':'退供应商','engineer':person('engineer'),'risk':'演示：参数不符合样机要求','reason':'5个来料参数偏差，退回重新筛选'})
  approve('flow:concession:'+k,'sc_concession',concession,complete=i==0)
  action('arrival-inspected:'+k,'sc_arrival',arrival,'sc_arrival_step2')
  model('purchase-return:'+k,'sc_purchase_return',{'title':names[i]+'采购退料','source':ref(arrival),'material':ref(mat),'warehouse':ref(wh),'batch':batch,'quantity':5,'quality':'不良','owner':person('store'),'reason':'演示检验不合格，待审批'})
  issue_request=model('issue-request:'+k,'sc_issue_request',{'title':names[i]+'研发领料申请','owner':person('engineer'),'warehouse':ref(wh),'purpose':'研发试验','required_date':'2026-11-01','items':[{**line,'quantity':20}]})
  issue_request=approve('flow:issue-request:'+k,'sc_issue_request',issue_request)
  issue=model('issue:'+k,'sc_issue',{'title':names[i]+'研发出库','request':ref(issue_request),'material':ref(mat),'warehouse':ref(wh),'location':ref(loc),'batch':batch,'quantity':20,'operation_date':'2026-10-30','owner':person('store'),'recipient':person('engineer'),'scan_material':mat['data']['code'],'scan_location':loc['data']['code']})
  action('issue-prepared:'+k,'sc_issue',issue,'sc_issue_step1');action('issue-handover:'+k,'sc_issue',issue,'sc_issue_step2')
  ret=model('return:'+k,'sc_return',{'title':names[i]+'研发余料退回','source':ref(issue),'material':ref(mat),'warehouse':ref(wh),'batch':batch,'quantity':2,'quality':'合格','owner':person('store'),'reason':'研发试验余料退回（演示）'})
  approve('flow:return:'+k,'sc_return',ret,complete=i==0)
  transfer=model('transfer:'+k,'sc_transfer',{'title':names[i]+'跨仓调拨','material':ref(mat),'from_warehouse':ref(wh),'to_warehouse':ref(old('warehouse:1')),'quantity':10,'owner':person('store'),'plan_date':'2026-11-01'})
  transfer=approve('flow:transfer:'+k,'sc_transfer',transfer)
  job=model('transfer-task:'+k,'sc_transfer_task',{'title':names[i]+'调拨交接','transfer':ref(transfer),'material':ref(mat),'owner':person('store'),'sent':10,'received':10 if i==0 else 0,'receiver':person('engineer'),'sent_date':'2026-10-30'})
  for j in range(3 if i==0 else 1):action('transfer-step:'+k+':'+str(j),'sc_transfer_task',job,'sc_transfer_task_step'+str(j+1))
  count=model('count:'+k,'sc_count',{'title':names[i]+'月末盘点','warehouse':ref(wh),'owner':person('store'),'count_date':'2026-10-30','scope':'专项盘点','items':[{'material':ref(mat),'batch':batch,'book_qty':35,'counted_qty':34}]})
  for j in range(3):action('count-step:'+k+':'+str(j),'sc_count',count,'sc_count_step'+str(j+1))
  adjust=model('adjustment:'+k,'sc_adjustment',{'title':names[i]+'盘点差异核对','count':ref(count),'warehouse':ref(wh),'material':ref(mat),'batch':batch,'book_qty':35,'actual_qty':34,'owner':person('store')})
  approve('flow:adjustment:'+k,'sc_adjustment',adjust,complete=i==0,reviewer='finance')
  model('reconciliation:'+k,'sc_reconciliation',{'title':names[i]+'月度采购对账','supplier':ref(sup),'owner':person('finance'),'from_date':'2026-10-01','to_date':'2026-10-30','currency':'CNY','items':[{'order':ref(order),'received':176,'returned':16,'invoiced':0,'paid':0,'difference':'演示对账，金蝶未接入，金额需核对'}],'conclusion':'待核对演示采购与验收数量'})
  review=model('supplier-review:'+k,'sc_supplier_review',{'title':names[i]+'供应商月度评价','supplier':ref(sup),'period':'2026-10','owner':person('buyer'),'quality_score':92,'delivery_score':85+i,'cost_score':88,'service_score':95,'evidence':'虚构评分：交付及时率、来料检验与服务','improvement':'改善长交期物料备货','due_date':'2026-11-15'})
  action('supplier-scored:'+k,'sc_supplier_review',review,'sc_supplier_review_step1')
 mat=old('material:1');wh=old('warehouse:1')
 alt=model('alternative:0','sc_alternative',{'title':'功率MOS替代料验证','material':ref(mat),'alternative':ref(old('material:5')),'project':ref(old('project:0')),'reason':'停产 EOL','engineer':person('engineer'),'technical':'需复核导通电阻、开关损耗、栅极驱动与封装兼容性','evidence':'演示验证结论，实际选型需工程评审'})
 approve('flow:alternative','sc_alternative',alt,complete=False)
 disp=model('disposal:0','sc_disposal',{'title':'呆滞MOS项目复用','material':ref(mat),'warehouse':ref(wh),'batch':TAG+'-LOT1','quantity':100,'reason':'设计变更','method':'项目复用','estimated_recovery':350,'currency':'CNY','owner':person('manager')})
 disp=approve('flow:disposal','sc_disposal',disp,reviewer='finance')
 work=model('disposal-task:0','sc_disposal_task',{'title':'呆滞MOS复用执行','disposal':ref(disp),'material':ref(mat),'owner':person('store'),'quantity':100,'actual_recovery':350,'currency':'CNY','result':'演示复用，等待金蝶确认，不作真实库存核销'})
 for j in range(3):action('disposal-step:'+str(j),'sc_disposal_task',work,'sc_disposal_task_step'+str(j+1))
 print('All 32 supply ledgers populated; no real ERP posting.',flush=True)

def extras():
 for prefix,kind in [('quotes','quotes'),('orders','orders'),('contract','contracts'),('sample','samples'),('invoice','invoices'),('registration','registrations')]:
  for i in range(2):
   key='crm-submit:'+kind+':'+str(i);r=old(prefix+':'+str(i))
   if key not in state['objects']:
    submitted=req('POST','/crm/records/'+kind+'/'+r['id']+'/submit',{'version':r['version'],'requestId':rid(key),'reason':TAG+' 虚构交易审批演示'})
    run_id=submitted['approvals'][0]['run_id'];record_id=rows('SELECT record_id FROM workflow_run WHERE id='+lit(run_id))[0]['record_id']
    remember(key,'workflow_run',{'id':run_id},modelId='crm_approval',recordId=record_id)
    remember(key+':snapshot','model_record',{'id':record_id},modelId='crm_approval')
   if i==0:
    snapshot=req('GET','/models/crm_approval/records/'+state['objects'][key]['recordId']);approve(key,'crm_approval',snapshot)
 catalog={c['key']:c for c in req('GET','/crm/catalog')}
 for i in range(4):
  for prefix,kind,index in [('customer','customers',min(i+1,3)),('opportunity','opportunities',min(i+1,3)),('activity','activities',1 if i<2 else 0)]:
   key='crm-stage:'+prefix+str(i)
   if key in state['operations']:continue
   r=old(prefix+':'+str(i));target=catalog[kind]['states'][index]
   if r['status']!=target:req('POST','/crm/records/'+kind+'/'+r['id']+'/transition',{'version':r['version'],'requestId':rid(key),'status':target,'reason':TAG+'演示业务进度'})
   state['operations'][key]=True;persist()
 # A new demonstration pool, with only the dedicated new customer moved into it.
 if 'pool:0' not in state['objects']:
  pool=req('POST','/admin/crm/pools',{'id':None,'version':0,'name':'【演示】电源方案待分配客户','departmentId':org('营销中心')['id'],'claimMode':'SELF','protectDays':30,'recycleDays':90,'capacity':30,'enabled':True});remember('pool:0','crm_pool',pool)
 c=crm('pool-customer:0','customers','澄星智能家居（待分配）',{'level':'C 普通客户','industry':'智能硬件','source':'官网咨询','region':'深圳','contact':'演示客户联系人'})
 if 'pool-customer:assigned' not in state['operations']:
  req('POST','/crm/customers/'+c['id']+'/ownership',{'version':c['version'],'requestId':rid('pool-customer:assigned'),'owner':None,'poolId':state['objects']['pool:0']['id'],'securityLevel':0,'members':[]});state['operations']['pool-customer:assigned']=True;persist()
 audience=[{'type':'ALL','id':'*','descendants':False,'minLevel':0,'maxLevel':100}]
 if 'notice-category' not in state['objects']:remember('notice-category','notice_category',req('POST','/admin/notice-categories',{'name':'演示 · 全系统协同资讯'}))
 for i,(title,body) in enumerate([('研发与采购周协同安排','聚焦PD20W和65W GaN样机交付，核对研发任务、物料到货与技术资料。'),('企业协同平台体验指引','菜单内已有客户、研发、采购、仓库、人事与工资演示资料，可以体验流程审批、台账关联与文档查看。'),('月末考勤与工资核对提示','演示：员工核对自己的考勤与工资条，工资均为虚构计算，不代表实际薪资与银行发放。')]):
  key='notice:'+str(i)
  if key not in state['objects']:remember(key,'notice',req('POST','/admin/notices',{'title':'【演示】'+title,'categoryId':state['objects']['notice-category']['id'],'content':[{'type':'heading','text':title},{'type':'paragraph','text':body},{'type':'quote','text':TAG+' 虚构演示资料，不是正式公司通知。'}],'attachments':[],'audience':audience,'pinned':i==0,'requireAck':False,'publishAt':None,'expiresAt':None}))
  n=req('GET','/admin/notices/'+state['objects'][key]['id'])
  if n['status']=='DRAFT':req('POST','/admin/notices/'+n['id']+'/publish',{'version':n['version']})
 for i,(date,start,end,title) in enumerate([('2026-10-30','16:00','16:30','研发周例会与风险复核'),('2026-10-31','09:30','10:30','客户需求与样机演示'),('2026-11-02','10:00','10:30','采购交期与呆滞库存盘点'),('2026-11-02','14:00','15:00','月度考勤与工资核对')]):
  key='calendar:'+str(i)
  if key not in state['objects']:remember(key,'calendar',req('POST','/calendar',{'title':'【演示】'+title,'description':TAG+' 虚构协同日程，仅供系统体验。','location':'演示会议室','startsAt':date+'T'+start+':00+08:00','endsAt':date+'T'+end+':00+08:00','allDay':False,'participants':['employee']+[person(u)['id'] for u in ['manager','sales','engineer','store','finance']],'remindMinutes':0,'requestId':rid(key),'targetType':None}))
 cats=req('GET','/documents/categories')['items'];cat=next(c for c in cats if c['name']=='操作手册')
 for kind,label in [('docx','Word'),('xlsx','Excel'),('pptx','PPT')]:
  key='office:'+kind
  if key not in state['objects']:remember(key,'document',req('POST','/documents/office/create',{'categoryId':cat['id'],'title':'【演示】'+label+'在线编辑练习空白模板','type':kind,'requestId':rid(key)}))
  if not state['operations'].get(key):
   d=old(key);d=req('PUT','/documents/'+d['id']+'/scope',{'version':d['version'],'audience':audience,'editors':[{'type':'USER','id':'admin','descendants':False,'minLevel':0,'maxLevel':100}],'downloaders':audience});req('POST','/documents/'+d['id']+'/publish',{'version':d['version']});state['operations'][key]=True;persist()
 print('CRM approvals, notices, calendars and Office exercise entries ready.',flush=True)

def employee_examples():
 # Limit role correction to the eight users created and retained by this batch.
 for u,roles in {'engineer':['RD_MEMBER','MK_ENGINEER'],'hr':['HR_OPERATOR','TRAINING_MANAGER'],'finance':['PAYROLL_OPERATOR','PAYROLL_CASHIER','SC_FINANCE'],'sales':['MK_SALES','RD_SALES']}.items():
  key='demo-user-roles:'+u
  if key not in state['operations']:
   username=person(u)['id'];current=next(x for x in req('GET','/admin/users') if x['username']==username)
   req('PUT','/admin/access/users/'+username,{'version':current['version'],'orgId':current['orgId'],'securityLevel':current['securityLevel'],'roles':list(dict.fromkeys(current['roleIds']+roles)),'positions':current['positionIds']});state['operations'][key]=True;persist()
 for i in [0,2,3]:
  key='demo-customer-owner:'+str(i)
  if key not in state['operations']:
   c=old('customer:'+str(i));req('POST','/crm/customers/'+c['id']+'/ownership',{'version':c['version'],'requestId':rid(key),'owner':person('sales')['id'],'poolId':None,'securityLevel':0,'members':[{'username':person(u)['id'],'canEdit':False} for u in ['manager','engineer','quality','store','buyer']]});state['operations'][key]=True;persist()
 for u in ['engineer','sales','store']:
  for i,mid in enumerate(['hr_leave','hr_overtime']):
   key='own:'+u+':'+mid;r=model(key,mid,{'title':person(u)['label']+('计划休假' if i==0 else '项目交付加班'),'person':person(u),'kind':'年假' if i==0 else '工作日','start':'2026-11-02' if i==0 else '2026-10-30','end':'2026-11-02' if i==0 else '2026-10-30','hours':4 if i==0 else 2,'reason':'虚构演示，展示本人申请、审批进度与消息。'},sessions[u]);approve('flow:'+key,mid,r,complete=i==1,session=sessions[u])
 print('Employee role views and own applications ready.',flush=True)

def finishing():
 for key,obj in list(state['objects'].items()):
  if obj['kind']=='model_record' and obj.get('modelId')=='rd_task':
   r=old(key)
   if '演示' not in r['data']['title']:update('rd_task',r,{'title':'【演示】'+r['data']['title']})
 for i in range(2):
  action('project-di:'+str(i),'rd_project',old('project:'+str(i)),'rd_stage_0')
  for mid,prefix in [('mk_person_target','sales-target:'),('mk_department_target','department-target:')]:
   key='demo-target-refresh:'+mid+str(i)
   if key in state['operations']:continue
   r=old(prefix+str(i))
   if mid=='mk_person_target':r=update(mid,r,{'owner':person('sales')})
   action(key,mid,r,mid+'_refresh')
 r=model('own:sales:mk_demand','mk_demand',{'title':'PD30W客户新需求（业务员待办示例）','customer':ref(old('customer:0')),'owner':person('sales'),'manager':person(),'priority':'正常项目','plan_start':'2026-11-02','plan_end':'2026-11-30','requirements':'虚构演示：轻薄PD30W电源，计划完成规格澄清与样机验证。','power':'30W','protocol':'PD3.0/PPS'},sessions['sales'])
 approve('flow:own:sales:demand','mk_demand',r,complete=False,session=sessions['sales'])

if __name__=='__main__':
 setup()
 for stage in sys.argv[1:] or ['content','crm','research','people','supply','extras','employees','finishing']:
  {'content':content,'crm':crm_data,'research':marketing_research,'people':people_finance,'supply':supply,'extras':extras,'employees':employee_examples,'finishing':finishing}[stage]()
 print('Retained objects',len(state['objects']),flush=True)
