"""Multi-role sales -> selected R&D tasks -> confirmed hours -> versioned delivery.
Uses installed configuration and real APIs; retires exact fixtures in finally.
"""
import json, uuid
import marketing_acceptance as m
from smoke import ROOT, checks, check, call, login
from cleanup_test_data import rows, lit, tx, event
from audit import sql

OUT=ROOT/'docs/verification/mobile-business';OUT.mkdir(parents=True,exist_ok=True)
m.OUT=OUT;m.h.tag='手机研发闭环验收-'+uuid.uuid4().hex[:8]
doc=None;cat=None

def main():
 global doc,cat
 m.h.a=login('admin')
 for role in ['MK_SALES','MK_MANAGER','RD_MANAGER','RD_MEMBER']:m.user(role)
 m.user('MK_SALES','OUTSIDER')
 customer=m.crm('customers',{'level':'B 重点客户'})
 m.req('POST','/crm/customers/'+customer['id']+'/ownership',dict(requestId=str(uuid.uuid4()),version=customer['version'],owner=m.h.sessions['MK_SALES'][0],poolId=None,securityLevel=0,members=[dict(username=u,canEdit=False) for role,(u,s) in m.h.sessions.items() if role!='OUTSIDER']))
 opportunity=m.crm('opportunities',dict(amount='10000',currency='CNY',expected_date='2026-11-30',probability=60,need='PD20W 温升与安规验证'),customer=customer)
 initial=m.req('GET','/model-references/initial?model=mk_demand&view=main&field=opportunity&id='+opportunity['id'],role='MK_SALES')['data']
 demand=m.create('mk_demand',{**initial,'manager':m.person('RD_MANAGER'),'priority':'正常项目','plan_end':'2026-11-30'})
 demand=m.approve('mk_demand',demand)
 initial=m.req('GET','/model-references/initial?model=rd_request&view=main&field=demand&id='+demand['id'],role='MK_SALES')['data']
 request=m.create('rd_request',{**initial,'manager':m.person('RD_MANAGER'),'selected_tasks':[dict(name=m.h.tag+' '+kind,task_type=kind,assignee=m.person('RD_MEMBER'),reviewer=m.person('RD_MANAGER'),plan_start='2026-10-30',plan_end='2026-11-20',estimated_hours=8,acceptance='固定版本交付') for kind in ['原理图','首次调试']]})
 request=m.approve('rd_request',request,reviewer='RD_MANAGER')
 projects=rows("SELECT id FROM model_record WHERE model_id='rd_project' AND data->'request'->>'id'="+lit(request['id']))
 for r in projects:m.h.fixture.register('records',r['id'])
 check('Approved sales demand creates one R&D project',len(projects)==1)
 project=m.req('GET','/models/rd_project/records/'+projects[0]['id'],role='RD_MANAGER')
 tasks=rows("SELECT id FROM model_record WHERE model_id='rd_task' AND data->'project'->>'id'="+lit(project['id']))
 for r in tasks:m.h.fixture.register('records',r['id'])
 check('Only the two selected tasks are created and assigned',len(tasks)==2)
 m.req('GET','/models/rd_project/records/'+project['id'],role='OUTSIDER',status=404)
 check('Unrelated salesperson cannot read the project',True)
 task=m.req('GET','/models/rd_task/records/'+tasks[0]['id'],role='RD_MEMBER')
 check('Assigned engineer reads the linked project',m.req('GET','/models/rd_project/records/'+project['id'],role='RD_MEMBER')['id']==project['id'])
 task=m.action('rd_task',task,'ready','RD_MANAGER');task=m.action('rd_task',task,'start','RD_MEMBER')
 hours=m.create('rd_hours',dict(project=m.ref(project),task=m.ref(task),person=m.person('RD_MEMBER'),work_date='2026-10-30',hours=2.5,work_note='电源方案验证',status='待确认'),'RD_MEMBER')
 hours=m.action('rd_hours',hours,'confirm','RD_MANAGER')
 check('Supervisor confirms engineer hours',hours['data']['status']=='已确认')
 metric=m.req('GET','/models/rd_project/records/'+project['id']+'/metrics',role='RD_MEMBER')['items']
 check('Confirmed project hours aggregate without invented ERP income',next(x for x in metric if x['id']=='hours')['value']==2.5 and next(x for x in metric if x['id']=='sales')['status']=='WAITING_SOURCE')
 cat=m.req('POST','/admin/engine-categories/documents',dict(name=m.h.tag,description='隔离验收后归档',sortOrder=9999))
 uploaded=call(m.h.sessions['RD_MEMBER'][1],'POST','/api/documents/upload',files={'file':('acceptance.txt',b'Isolated versioned delivery','text/plain')});assert uploaded.status_code==200
 doc=m.req('POST','/documents',dict(categoryId=cat['id'],title=m.h.tag,fileId=uploaded.json()['id'],requestId=str(uuid.uuid4())),role='RD_MEMBER')
 audience=[dict(type='USER',id=m.h.sessions[r][0],minLevel=0,maxLevel=100,descendants=False) for r in ['RD_MEMBER','RD_MANAGER']]+[dict(type='USER',id='admin',minLevel=0,maxLevel=100,descendants=False)]
 doc=m.req('PUT','/documents/'+doc['id']+'/scope',dict(version=doc['version'],audience=audience,editors=audience,downloaders=audience),role='RD_MEMBER')
 docref={'id':doc['id'],'label':doc['title'],'revision':doc['revision']}
 task=m.edit('rd_task',task,dict(document=docref,delivery_note='固定版本的验收交付'),'RD_MEMBER')
 delivery=m.create('rd_delivery',dict(project=m.ref(project),task=m.ref(task),document=docref,revision_note='交付 V1',submitted_by=m.person('RD_MEMBER'),delivered_on='2026-10-30'),'RD_MEMBER')
 task=m.action('rd_task',task,'submit','RD_MEMBER');task=m.action('rd_task',task,'accept','RD_MANAGER')
 check('Engineer submits and manager accepts the versioned delivery',task['data']['status']=='已完成' and delivery['data']['document']['revision']==doc['revision'])
 check('Second unselected-for-completion task remains independent',m.req('GET','/models/rd_task/records/'+tasks[1]['id'],role='RD_MEMBER')['data']['status']!='已完成')
 check('Task transitions and field updates have history',m.req('GET','/models/rd_task/records/'+task['id']+'/history/page',role='RD_MANAGER')['total']>=4)
 check('Approval and changes have server audit',int(sql('SELECT count(*) FROM audit_event WHERE resource_id='+lit(request['id'])+" AND stage='BUSINESS'"))>0)

if __name__=='__main__':
 try:main()
 finally:
  try:
   m.h.fixture.cleanup()
   if doc:
    current=m.req('GET','/documents/'+doc['id'])
    m.req('POST','/documents/'+doc['id']+'/state',dict(version=current['version'],action='archive'))
   if cat:
    assert sql('SELECT count(*) FROM enterprise_document WHERE category_id='+lit(cat['id'])+' AND NOT archived')=='0'
    tx("UPDATE engine_category SET deleted_at=now(),version=version+1,updated_by='system:fixture-cleanup' WHERE id="+lit(cat['id'])+' AND deleted_at IS NULL;'+event({'id':m.h.fixture.id},'document-category',[cat['id']]))
  finally:
   try:m.cleanup()
   finally:(OUT/'rd-results.json').write_text(json.dumps(dict(fixtureId=m.h.fixture.id,checks=checks,document=doc['id'] if doc else None),ensure_ascii=False,indent=2),'utf-8')
