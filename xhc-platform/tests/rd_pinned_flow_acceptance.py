"""Exercise the installed R&D configuration without republishing it; clean exact IDs."""
import uuid,json
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup

def main():
    a=login('admin');f=FixtureCleanup();tag='TEMP-RDPIN-'+uuid.uuid4().hex[:8];checks=[]
    out=ROOT/'docs/verification/engine-separation-20261116/rd-pinned-checks.json'
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:700]);return r.json()
    def check(name,ok):
        checks.append(dict(name=name,passed=bool(ok)));out.write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name
    def registerGenerated():
        for mid in ['rd_task','rd_project']:
            rows=req('GET',f'/models/{mid}/records?q={tag}&pageSize=100')['items']
            for r in rows:f.register('records',r['id'])
    try:
        flow=req('GET','/flows/start-options/rd_initiation');form=req('GET',f'/flows/rd_initiation/start-form?version={flow["version"]}&revision={flow["revision"]}')
        check('Initiation keeps its published form snapshot',form['version']==flow['model_version'])
        customer=req('GET','/crm/records/customers?pageSize=10')['items'][0]
        person=dict(id='admin',label='平台管理员')
        data=dict(title=tag,customer=dict(id=customer['id'],label=customer.get('name','客户')),manager=person,sales=person,work_type='从零到一',priority='正常项目',requirements='临时端到端验收；结束清理',plan_start='2026-11-16',plan_end='2026-11-20',selected_tasks=[dict(name=tag+' '+kind,task_type=kind,assignee=person,reviewer=person,estimated_hours=2,plan_start='2026-11-16',plan_end='2026-11-20',acceptance='临时验收后清理') for kind in ['原理图','Layout']])
        for count,priority in enumerate(['正常项目','加急插单'],1):
            record=req('POST','/models/rd_request/records',dict(schemaVersion=form['version'],requestId=str(uuid.uuid4()),data={**data,'title':tag+' '+priority,'priority':priority,'urgent_reason':'临时插单路径验收'},workflow=dict(id=flow['id'],version=flow['version'],revision=flow['revision'])));f.register('records',record['id'])
            run=req('POST','/flows/runs',dict(workflowId=flow['id'],workflowVersion=flow['version'],workflowRevision=flow['revision'],recordId=record['id'],recordVersion=record['version'],requestId=str(uuid.uuid4())));f.register('runs',run['id'])
            expected=['nreview'] if priority=='正常项目' else ['na22865be05a6','nreview']
            for node in expected:
                run=req('GET','/flows/runs/'+run['id'])
                check(priority+' enters expected real node '+node,run['status']=='PENDING' and run['nodeId']==node and bool(run['taskId']))
                check(priority+' no premature project before archive',req('GET',f'/models/rd_project/records?q={tag}')['total']==count-1)
                run=req('POST','/flows/runs/'+run['id']+'/decision',dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',comment='临时链路验收',patch={}))
            registerGenerated()
            check(priority+' completes archive',run['status']=='APPROVED')
            check(priority+' archive creates one project',req('GET',f'/models/rd_project/records?q={tag}')['total']==count)
            check(priority+' archive creates only the two selected tasks',req('GET',f'/models/rd_task/records?q={tag}')['total']==2*count)
    finally:
        registerGenerated();f.cleanup();check('R&D test records cleaned',True)

if __name__=='__main__':main()
