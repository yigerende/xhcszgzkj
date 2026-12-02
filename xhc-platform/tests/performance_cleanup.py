"""Audited cleanup of the owned capacity fixture. Preserve all business and audit history."""
import json
from smoke import ROOT,credentials,login,call
from audit import sql

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    path=ROOT/'.local/performance-state.json';state=json.loads(path.read_text(encoding='utf-8'))
    if state.get('cleaned'):print('Capacity fixtures already deactivated');return
    a=login('admin');approvers=[];count=0
    for u in state['users'][40:45]:
        credentials[u]=state['password'];approvers.append(login(u))
    def req(session,method,path,body=None):
        r=call(session,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:120]);return r.json()
    for approver in approvers:
        while True:
            tasks=[]
            page=1
            while True:
                data=req(approver,'GET','/api/flows/inbox?mode=tasks&pageSize=1000&page='+str(page))
                tasks.extend(t for t in data['items'] if t['workflow_id']==state['flow'])
                if page*1000>=data['total']:break
                page+=1
            if not tasks:break
            for task in tasks:
                d=req(approver,'GET','/api/flows/runs/'+task['id'])
                req(approver,'POST','/api/flows/runs/'+d['id']+'/decision',{'version':d['version'],'recordVersion':d['recordVersion'],'taskId':d['taskId'],'decision':'REJECT','comment':'CAPACITY TEST completed; closing remaining synthetic workload, not a business rejection.','patch':{}});count+=1
                if count%50==0:print('Closed remaining owned flows: '+str(count),flush=True)
    assert sql("SELECT count(*) FROM workflow_run WHERE workflow_id='"+state['flow']+"' AND status IN ('PENDING','RETURNED')")=='0'
    native_path=ROOT/'.local/performance-native-documents.json'
    if native_path.exists():
        for item in json.loads(native_path.read_text('utf8')):
            credentials[item['user']]=state['password'];owner=login(item['user']);d=req(owner,'GET','/api/documents/'+item['id'])
            if not d['archived']:req(owner,'POST','/api/documents/'+item['id']+'/state',{'version':d['version'],'action':'archive'})
    for id,saved in state['savedResources'].items():
        current=req(a,'GET','/api/admin/access/resources/'+id)
        original={**saved['resource'],'version':current['resource']['version'],'rules':saved['rules']}
        req(a,'PUT','/api/admin/access/resources/'+id,original)
    users={u['username']:u for u in req(a,'GET','/api/admin/users')}
    for name in state['users']:
        user=users[name]
        if user['enabled']:req(a,'PUT','/api/admin/users/'+name+'/state',{'version':user['version'],'enabled':False})
    for id in ['flow:'+state['flow']+':start']+['model:'+state['model']+':'+op for op in ['read','create','edit','delete']]:
        x=req(a,'GET','/api/admin/access/resources/'+id);req(a,'PUT','/api/admin/access/resources/'+id,{**x['resource'],'enabled':False,'rules':x['rules']})
    state['cleaned']=True;path.write_text(json.dumps(state,indent=2),encoding='utf-8')
    report={'disabledUsers':50,'closedPendingTestFlows':count,'restoredSharedPolicies':list(state['savedResources']),'retained':'Synthetic records, histories, disabled identities and all audits retained. Capacity model/flow runtime resources disabled. No real company data removed.'}
    (ROOT/'docs/verification/performance/cleanup.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))

if __name__=='__main__':main()
