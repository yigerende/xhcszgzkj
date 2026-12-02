"""Cross-role initiation, reference consistency and live field/menu grants."""
import json,uuid
import configured_workspace_acceptance as t
from smoke import ROOT,login,check,checks,call
from audit import sql

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432';t.a=login('admin')
 seller,s=t.new_user('RD_SALES');manager,m=t.new_user('RD_MANAGER');member,e=t.new_user('RD_MEMBER');req=t.req
 customer=req('POST','/crm/records/customers',dict(name=t.tag+' 跨角色客户',securityLevel=0,data={'level':'C 普通客户'},requestId=str(uuid.uuid4())),s)
 req('POST','/crm/customers/'+customer['id']+'/ownership',dict(version=customer['version'],requestId=str(uuid.uuid4()),owner=seller,securityLevel=0,members=[dict(username=manager,canEdit=False)]))
 data=dict(title=t.tag+' 跨角色立项',customer={'id':customer['id'],'label':customer['name']},priority='正常项目',manager={'id':manager,'label':manager},requirements='跨角色审批验证',selected_tasks=[dict(name=t.tag+' 原理图',task_type='原理图',assignee={'id':member,'label':member},acceptance='验收交付')])
 application=t.create('rd_request',data,s);run=req('POST','/flows/runs',dict(workflowId='rd_initiation',workflowVersion=req('GET','/flows/catalog?modelId=rd_request&modelVersion=1')[0]['version'],recordId=application['id'],recordVersion=application['version'],requestId=str(uuid.uuid4())),s);t.runs.append(run['id'])
 path='/flows/runs/'+run['id'];r=req('GET',path,s=m);d=dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision='APPROVE',comment='研发主管实际审批',patch={'selected_tasks':[{**r['data']['selected_tasks'][0],'estimated_hours':4,'plan_start':'2026-10-28','plan_end':'2026-10-30'}]})
 req('POST',path+'/decision',d,m)
 p=req('GET','/models/rd_project/workspaces/main/records?q='+t.tag,s=s)['items'][0];check('Sales reads own approved project',p['data']['manager']['id']==manager)
 tasks=req('GET','/models/rd_project/records/'+p['id']+'/relations/tasks',s=m)['items'];task=tasks[0];check('Approval assignment and dates persisted',task['data']['assignee']['id']==member and task['data']['plan_end']=='2026-10-30')
 req('GET','/models/rd_project/records/'+p['id'],s=e)
 wrong=req('GET','/models/rd_project/workspaces/main/records?q=研发验收')['items'][-1]
 body=dict(title=t.tag+' 关联校验',project={'id':p['id'],'label':p['title']},task={'id':task['id'],'label':task['title']},person={'id':member,'label':member},work_date='2026-10-27',hours=1,work_note='验收',status='待确认')
 # Admin has both projects, so this is consistency denial rather than a scope denial.
 t.create('rd_hours',{**body,'project':{'id':wrong['id'],'label':wrong['title']}},status=400)
 oldref=body['project'];pdetail=t.detail('rd_project',p['id'],m);t.edit('rd_project',pdetail,{'title':pdetail['data']['title']+' 更名'},m)
 t.create('rd_hours',body,e);check('Same reference id survives title snapshot changes',True)
 scope=req('GET','/admin/model-security/rd_task');field=next(f for f in scope['fields'] if f['field_key']=='assignee');saved=req('GET','/admin/access/resources/'+field['read_resource'])
 try:
  req('PUT','/admin/access/resources/'+field['read_resource'],{**saved['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]})
  req('GET','/models/rd_task/workspaces/mine/records',s=e,status=403)
  record=t.detail('rd_task',task['id'],e);check('Hidden participant value removed', 'assignee' not in record['data'])
 finally:
  live=req('GET','/admin/access/resources/'+field['read_resource']);req('PUT','/admin/access/resources/'+field['read_resource'],{**live['resource'],'rules':saved['rules']})
 receipt=json.loads((ROOT/'.local/research-configuration-receipt.json').read_text('utf-8'));menu=receipt['menus']['mine'];saved=req('GET','/admin/access/resources/'+menu)
 try:
  req('PUT','/admin/access/resources/'+menu,{**saved['resource'],'rules':[]});req('GET','/models/rd_task/workspaces/mine/records',s=e,status=403)
 finally:
  live=req('GET','/admin/access/resources/'+menu);req('PUT','/admin/access/resources/'+menu,{**live['resource'],'rules':saved['rules']})
 for size in [10,50,100,1000]:check('Reference page size '+str(size),req('GET','/model-references?source=MODEL&target=rd_task&pageSize='+str(size),s=e)['pageSize']==size)
 req('GET','/model-references?source=MODEL&target=rd_labor_cost',s=e,status=403)
 print('Cross-role reference and permission acceptance passed',len(checks),flush=True)
if __name__=='__main__':
 try:main()
 finally:
  if t.a:
   for user in t.users:
    u=next(x for x in t.req('GET','/admin/users') if x['username']==user);t.req('PUT','/admin/users/'+user+'/state',dict(version=u['version'],enabled=False))
  (t.OUT/('edges-'+t.tag+'.json')).write_text(json.dumps(dict(checks=checks,tag=t.tag,users=t.users,records=t.records,runs=t.runs),ensure_ascii=False,indent=2),'utf-8')
