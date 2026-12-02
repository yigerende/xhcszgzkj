"""Published workflow hooks keep their target releases across new publications."""
import json, uuid
from copy import deepcopy
import configured_workspace_acceptance as t
from smoke import login, check, checks
from audit import sql

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 t.a=login('admin');req=t.req
 base=req('GET','/admin/flow-designs/rd_initiation');flow_id='rd_pin_'+uuid.uuid4().hex[:10]
 old=req('GET','/admin/flow-designs/rd_initiation/versions/1')['definition']
 current=base['definition'];assert old!=current
 f=req('POST','/admin/flow-designs',dict(id=flow_id,name=t.tag+' 版本隔离',categoryId=base['category_id'],definition=old))
 f=req('POST','/admin/flow-designs/'+flow_id+'/publish',{'version':f['version']})
 customer=req('POST','/crm/records/customers',dict(name=t.tag+' 版本客户',securityLevel=0,data={},requestId=str(uuid.uuid4())))
 def start(version,suffix):
  data=dict(title=t.tag+' '+suffix,customer={'id':customer['id'],'label':customer['name']},priority='正常项目',manager={'id':'admin','label':'管理员'},requirements='旧流程目标版本隔离验证',selected_tasks=[dict(name=t.tag+' 原理图',task_type='原理图',assignee={'id':'admin','label':'管理员'},acceptance='版本验收')])
  record=t.create('rd_request',data)
  run=req('POST','/flows/runs',dict(workflowId=flow_id,workflowVersion=version,recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())))
  t.runs.append(run['id']);return run
 first=start(1,'旧版本')
 f=req('PUT','/admin/flow-designs/'+flow_id,dict(name=f['name'],version=f['version'],definition=deepcopy(current)))
 req('POST','/admin/flow-designs/'+flow_id+'/publish',{'version':f['version']})
 second=start(2,'新版本')
 for run in [first,second]:
  p='/flows/runs/'+run['id'];r=req('GET',p)
  req('POST',p+'/decision',dict(version=r['version'],recordVersion=r['recordVersion'],taskId=r['taskId'],decision='APPROVE',comment='发布隔离验收',patch={}))
 projects=req('GET','/models/rd_project/workspaces/main/records?q='+t.tag)['items']
 check('Running old hook creates pinned V1 while new hook creates V2',sorted(p['schema_version'] for p in projects)==[1,2])
 for p in projects:
  t.records.append(('rd_project',p['id']))
  for child in req('GET','/models/rd_project/records/'+p['id']+'/relations/tasks')['items']:t.records.append(('rd_task',child['id']))
 resource=req('GET','/admin/access/resources/flow:'+flow_id+':start')
 req('PUT','/admin/access/resources/flow:'+flow_id+':start',{**resource['resource'],'rules':[]})
 print('Pinned workflow target acceptance passed',len(checks),flush=True)

if __name__=='__main__':
 try:main()
 finally:(t.OUT/('versions-'+t.tag+'.json')).write_text(json.dumps(dict(checks=checks,tag=t.tag,records=t.records,runs=t.runs),ensure_ascii=False,indent=2),'utf-8')
