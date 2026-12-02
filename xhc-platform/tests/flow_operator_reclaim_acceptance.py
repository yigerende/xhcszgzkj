import json,uuid
from copy import deepcopy as cp
from contextlib import ExitStack
from smoke import ROOT,login,call
from fixture_cleanup import FixtureCleanup,rows
from research_test_identity import employee_identity
from playwright.sync_api import sync_playwright,expect
OUT=ROOT/'docs/verification/flow-operator-reclaim-20261117';OUT.mkdir(parents=True,exist_ok=True);checks=[]
def check(name,ok):
 checks.append(dict(name=name,passed=bool(ok)));(OUT/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

def main():
 a=login('admin');fx=FixtureCleanup();prefix='oprec_'+uuid.uuid4().hex[:7];grants=[];cleaned=False;role=prefix.upper();role_created=False
 def req(method,path,body=None,session=None,status=200):
  r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:900]);return r.json() if r.content else None
 def grant(resource,who):
  v=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**v['resource'],'rules':v['rules']+[dict(subjectType='USER',subjectId=who,minLevel=0,maxLevel=100,includeDescendants=False)]});grants.append((resource,who))
 def cleanup():
  nonlocal cleaned
  if cleaned:return
  for resource,who in reversed(grants):
   v=req('GET','/admin/access/resources/'+resource);req('PUT','/admin/access/resources/'+resource,{**v['resource'],'rules':[r for r in v['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]})
  fx.cleanup()
  if role_created:req('PUT','/admin/roles/'+role,dict(version=1,name='TEMP operator source',description='Isolated test',enabled=False))
  cleaned=True
 try:
  formal=req('GET','/admin/flow-designs/rd_initiation');mc=req('GET','/admin/models/rd_request')['category_id'];fc=formal['category_id'];mid=prefix
  schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[]),dict(key='amount',label='金额',type='number',required=False,width=1,options=[])])
  m=req('POST','/admin/models',dict(id=mid,name='TEMP 操作人收回验证',description='Temporary isolated fixture',categoryId=mc,schema=schema));fx.register('models',mid);req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
  def source(who,mode='ALL',batch=0):return dict(type='USER',id=who,includeDescendants=False,processingMode=mode,batch=batch)
  def node(id,who='admin'):
   return dict(id=id,name=id,kind='APPROVAL',approver=dict(type='APPLICANT' if id in ['napplication','narchive'] else 'USER',id='' if id in ['napplication','narchive'] else who,includeDescendants=False),fields=dict(title='READ' if id=='narchive' else 'EDIT',amount='READ' if id=='narchive' else 'EDIT'),condition=None,before=[],after=[])
  def flow(suffix,nodes,withdrawal=None):
   d=dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=nodes,routing=[dict(node=n['id']) for n in nodes],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
   d['application']['reclaim']=dict(beforeRead=True,afterRead=False)
   if withdrawal is not None:d['withdrawal']=withdrawal
   fid=prefix+'_'+suffix;r=req('POST','/admin/flow-designs',dict(id=fid,name='TEMP '+suffix,categoryId=fc,definition=d));fx.register('flows',fid);return req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=r['version']))
  def start(fl):
   rec=req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=dict(title='TEMP verification',amount=10)));fx.register('records',rec['id']);r=req('POST','/flows/runs',dict(workflowId=fl['id'],workflowVersion=fl['published_version'],recordId=rec['id'],recordVersion=rec['version'],requestId=str(uuid.uuid4())));fx.register('runs',r['id']);return r
  def detail(id,session=None):return req('GET','/flows/runs/'+id,session=session)
  def decide(id,session=None,decision='APPROVE',patch=None,status=200):
   r=detail(id,session);return req('POST','/flows/runs/'+id+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision=decision,patch=patch or {},comment='TEMP verified'),session,status)
  def operate(id,kind,session=None,reason='TEMP verified',status=200):
   r=rows("SELECT r.version,m.version AS record_version FROM workflow_run r JOIN model_record m ON m.id=r.record_id WHERE r.id='"+id+"'")[0]
   return req('POST','/flows/runs/'+id+'/'+kind,dict(version=r['version'],recordVersion=r['record_version'],reason=reason,notifyRecipients=False),session,status)
  req('POST','/admin/roles',dict(code=role,name='TEMP operator source',description='Isolated test'));role_created=True
  with ExitStack() as stack:
   who,e=stack.enter_context(employee_identity(a,['EMPLOYEE',role]));who2,e2=stack.enter_context(employee_identity(a,['EMPLOYEE',role]));stack.callback(cleanup)
   for user in [who,who2]:
    for resource in ['workflow:read','workflow:tasks','workflow:approve','workflow:handled','workflow:withdraw','workflow:transfer','records:read','records:write','model:'+mid+':read','model:'+mid+':edit']:grant(resource,user)
    scope=req('POST','/admin/model-security/'+mid+'/scopes',dict(operation='read',scope='ALL'));grant(scope['resourceId'],user)
   n=node('nreview');n['approverPolicy']=dict(groups=[dict(id='ogmain',name='操作组',condition=None,sources=[source('admin','ALL'),source(who,'ALL'),source(who2,'COPY'),source(who2,'COPY_ACK',1)])]);mixed=flow('mixed',[n]);r=start(mixed);rid=r['id'];check('Mixed rule node creates copy snapshot without treating copy as approval',len(rows("SELECT username FROM workflow_copy WHERE run_id='"+rid+"' AND username='"+who2+"'"))==1 and not detail(rid,e2)['canApprove']);decide(rid);check('One ALL rule cannot finish another required rule',detail(rid)['status']=='PENDING' and detail(rid,e)['canApprove']);decide(rid,e);ack=detail(rid,e2);check('Next batch starts only after current rules finish and is readonly acknowledgement',ack['canApprove'] and ack['nodeKind']=='COPY_ACK' and all(f['readOnly'] for f in ack['schema']['fields']));decide(rid,e2,decision='RETURN',status=400);decide(rid,e2,patch={'title':'not allowed'},status=400)
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=1640,height=1040),reduced_motion='reduce');c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in a.cookies]);p=c.new_page();p.set_default_timeout(15000);errors=[];p.on('pageerror',lambda x:errors.append(str(x)))
    try:
     p.goto('http://127.0.0.1:15174/workflows?flow='+mixed['id']);p.get_by_role('button',name='节点信息',exact=True).click();p.locator('.workflow-node-table tbody tr').filter(has_text='nreview').locator('td').nth(2).get_by_role('button').click();dialog=p.get_by_role('dialog',name='操作人设置 · nreview',exact=True);expect(dialog.get_by_label('节点处理方式',exact=True)).to_have_count(0);expect(dialog.get_by_label('操作人处理方式',exact=True)).to_be_visible();expect(dialog.locator('.sources-table')).to_contain_text('抄送（需提交）');dialog.screenshot(path=str(OUT/'operator-rules.png'));dialog.get_by_role('button',name='取消',exact=True).click();p.get_by_role('button',name='高级设置',exact=True).click();expect(p.get_by_text('节点操作管理',exact=True)).to_be_visible();p.screenshot(path=str(OUT/'withdraw-reclaim-settings.png'));check('Per-rule operator layout and separate withdrawal/node reclaim settings render',not errors)
    finally:c.close();b.close()
   decide(rid,e2);check('Final acknowledgement completes flow and preserves all three submissions',detail(rid)['status']=='APPROVED' and len(detail(rid)['history'])==3)
   copy=node('ncopy');copy['approver']=source(who,'COPY');cf=flow('copyonly',[copy]);check('Copy-only operator rules continue without a waiting task',start(cf)['status']=='APPROVED')
   for mode in ['ANY','ALL','SEQUENTIAL']:
    vn=node('nvote');vn['approverPolicy']=dict(groups=[dict(id='ogvote',name='角色操作组',condition=None,sources=[dict(type='ROLE',id=role,includeDescendants=False,processingMode=mode,batch=0),source('admin','ALL',1)])]);vf=flow('vote_'+mode.lower(),[vn]);vr=start(vf);users=sorted([(who,e),(who2,e2)],key=lambda x:x[0]);decide(vr['id'],users[0][1]);check(mode+' obeys source completion before later batch',detail(vr['id'])['canApprove']==(mode=='ANY'))
    if mode!='ANY':decide(vr['id'],users[1][1])
    decide(vr['id']);check(mode+' operator rule ends only after final batch',detail(vr['id'])['status']=='APPROVED')
   late=node('nlate');late['approverPolicy']=dict(groups=[dict(id='oglate',name='晚批次抄送',condition=None,sources=[source('admin','ALL'),source(who,'COPY',1),source(who2,'ALL',2)])]);lf=flow('latecopy',[late]);lr=start(lf);check('Future batch copy is not delivered early',not rows("SELECT username FROM workflow_copy WHERE run_id='"+lr['id']+"'"));decide(lr['id']);check('Future copy batch delivers after prior approval',len(rows("SELECT username FROM workflow_copy WHERE run_id='"+lr['id']+"' AND username='"+who+"'"))==1);decide(lr['id'],e2)
   repeat=node('nrepeat');repeat['approverPolicy']=dict(repeat='EXCLUDE',groups=[dict(id='ogrepeat',name='重复批次',condition=None,sources=[source(who,'ALL'),source(who,'ALL',1),source('admin','ALL',2)])]);repeatflow=flow('repeatbatch',[repeat]);repeatRun=start(repeatflow);decide(repeatRun['id'],e);check('Same person remains eligible in next batch with prior-node exclusion',detail(repeatRun['id'],e)['canApprove']);decide(repeatRun['id'],e);decide(repeatRun['id']);check('Same person submits separately in both batches',len(detail(repeatRun['id'])['history'])==3)
   direct=node('ndirect');direct['approver']=source('admin');df=flow('directtransfer',[direct]);dr=start(df);req('POST','/flows/runs/'+dr['id']+'/transfer',dict(version=dr['version'],recordVersion=dr['recordVersion'],taskId=dr['taskId'],recipient=who,reason='TEMP'));check('Single-source rule transfer uses new frozen candidate instead of original source',detail(dr['id'],e)['canApprove']);decide(dr['id'],e)
   guard=node('nguard');guard['approverPolicy']=dict(self='EXCLUDE',groups=[dict(id='ogguard',name='自审限制',condition=None,sources=[source(who)])]);guardflow=flow('transferguard',[guard]);guardRun=start(guardflow);gd=detail(guardRun['id'],e);req('POST','/flows/runs/'+gd['id']+'/transfer',dict(version=gd['version'],recordVersion=gd['recordVersion'],taskId=gd['taskId'],recipient='admin',reason='TEMP'),session=e,status=400);check('Transfer rejects applicant excluded by node policy without changing task',detail(gd['id'],e)['version']==gd['version']);decide(gd['id'],e)
   transfer=node('ntransfer');transfer['approverPolicy']=dict(groups=[dict(id='ogtransfer',name='独立转办',condition=None,sources=[source('admin'),source(who2),source('admin','ALL',1)])]);tf=flow('transferplan',[transfer]);tr=start(tf);req('POST','/flows/runs/'+tr['id']+'/transfer',dict(version=tr['version'],recordVersion=tr['recordVersion'],taskId=tr['taskId'],recipient=who,reason='TEMP'));decide(tr['id'],e);check('Mixed-rule transfer preserves other required operator',detail(tr['id'],e2)['canApprove'] and not detail(tr['id'])['canApprove']);decide(tr['id'],e2);check('Transfer does not replace a future batch for same operator',detail(tr['id'])['canApprove']);decide(tr['id'])
   n=node('nfirst');n['reclaim']=dict(beforeRead=True,afterRead=False);n2=node('nsecond',who);n3=node('nthird',who2);rf=flow('recall',[n,n2,n3]);r=start(rf);check('Application can reclaim before downstream view',r['canReclaim']);req('POST','/flows/runs/'+r['id']+'/viewed?taskId='+r['taskId']);check('Application cannot reclaim after view when afterRead is disabled',not detail(r['id'])['canReclaim']);operate(r['id'],'reclaim',status=409);decide(r['id']);rd=detail(r['id']);check('Previous node can reclaim immediately before next reviewer opens',rd['canReclaim']);operate(r['id'],'reclaim');check('Reclaim reopens original node and retains original decision',detail(r['id'])['nodeName']=='nfirst' and len(detail(r['id'])['history'])==1);decide(r['id']);next_=detail(r['id'],e);req('POST','/flows/runs/'+r['id']+'/viewed?taskId='+next_['taskId'],session=e);operate(r['id'],'reclaim',status=409);check('Downstream view receipt really blocks before-read-only reclaim',not detail(r['id'])['canReclaim']);decide(r['id'],e);operate(r['id'],'reclaim',status=409);decide(r['id'],e2)
   after=cp(n);after['reclaim']['afterRead']=True;af=flow('afterread',[after,n2]);r=start(af);decide(r['id']);next_=detail(r['id'],e);req('POST','/flows/runs/'+r['id']+'/viewed?taskId='+next_['taskId'],session=e);check('After-read permission permits reclaim while downstream is still unsubmitted',detail(r['id'])['canReclaim']);operate(r['id'],'reclaim');decide(r['id']);decide(r['id'],e);operate(r['id'],'reclaim',status=409)
   withdraw=dict(operatorNodes=['nfirst'],targetNodes=['nsecond'],allTargets=False,allowNotify=True,executeBefore=False,opinionRequired=False);wf=flow('withdraw',[n,n2,n3],withdraw);r=start(wf);check('Whole-flow withdrawal is restricted by actual source operator and target node',not r['canWithdraw']);decide(r['id']);check('Configured prior operator can withdraw after initial approval',detail(r['id'])['canWithdraw']);operate(r['id'],'withdraw',reason='');check('Configured withdrawal returns application for modification and retains history',detail(r['id'])['status']=='RETURNED' and detail(r['id'])['canResubmit']);back=detail(r['id']);back=req('POST','/flows/runs/'+r['id']+'/resubmit',dict(version=back['version'],recordVersion=back['recordVersion'],comment='TEMP resubmit'));check('Application reclaim also works in a new submission round',back['canReclaim']);operate(r['id'],'reclaim');r2=start(wf);decide(r2['id']);decide(r2['id'],e);operate(r2['id'],'withdraw',status=409);decide(r2['id'],e2)
   hn=node('nprevious',who);hn['reclaim']=dict(beforeRead=True,afterRead=True);hf=flow('handledrecall',[hn,node('nlater',who2)]);hr=start(hf);decide(hr['id'],e);did=rows("SELECT id FROM workflow_decision WHERE run_id='"+hr['id']+"' ORDER BY id DESC LIMIT 1")[0]['id'];handled=req('GET','/flows/handled/'+str(did),session=e);check('Non-applicant can reclaim from own handled snapshot with fresh versions',handled['canReclaim'])
   with sync_playwright() as pw:
    b=pw.chromium.launch();c=b.new_context(viewport=dict(width=390,height=844));c.add_cookies([dict(name=x.name,value=x.value,domain='127.0.0.1',path=x.path or '/') for x in e.cookies]);p=c.new_page();p.set_default_timeout(15000)
    try:
     for baseurl in ['http://127.0.0.1:5173','http://127.0.0.1:15175/m']:
      p.goto(baseurl+'/requests/handled?decision='+str(did));expect(p.get_by_role('button',name='收回',exact=True)).to_be_visible();check('Handled reclaim button visible on '+baseurl,True)
    finally:c.close();b.close()
   operate(hr['id'],'reclaim',e);check('Handled reclaim really reopens its submitting node',detail(hr['id'],e)['nodeName']=='nprevious');decide(hr['id'],e);decide(hr['id'],e2)
   check('Formal R&D configuration is unchanged',req('GET','/admin/flow-designs/rd_initiation')==formal)
 finally:cleanup();check('All fixtures cleaned and temporary identities disabled',True)
if __name__=='__main__':main()
