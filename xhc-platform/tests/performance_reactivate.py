"""Reuse retained local capacity fixtures via audited APIs, without another synthetic preload."""
import json
from smoke import ROOT,login,call
from audit import sql,literal

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 path=ROOT/'.local/performance-state.json';state=json.loads(path.read_text(encoding='utf-8'))
 assert state.get('prepared') and state.get('cleaned') and len(state['users'])==50
 assert all(u.startswith('cap_'+state['tag']+'_') for u in state['users'])
 assert sql('SELECT count(*) FROM workflow_run WHERE workflow_id='+literal(state['flow'])+" AND status IN ('PENDING','RETURNED')")=='0'
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 saved={key:req('GET','/api/admin/access/resources/'+key) for key in state['savedResources']}
 state.update(savedResources=saved,cleaned=False,reusedPreload=True);path.write_text(json.dumps(state,indent=2),encoding='utf-8')
 for key,old in saved.items():
  rules=old['rules']+[{'subjectType':'ROLE','subjectId':state['approverRole'],'minLevel':0,'maxLevel':100,'includeDescendants':False}]
  req('PUT','/api/admin/access/resources/'+key,{**old['resource'],'rules':rules})
 for key in ['flow:'+state['flow']+':start']+['model:'+state['model']+':'+op for op in ['read','create','edit','delete']]:
  old=req('GET','/api/admin/access/resources/'+key);req('PUT','/api/admin/access/resources/'+key,{**old['resource'],'enabled':True,'rules':old['rules']})
 users={u['username']:u for u in req('GET','/api/admin/users')}
 for name in state['users']:
  user=users[name]
  assert not user['enabled']
  req('PUT','/api/admin/users/'+name+'/state',{'version':user['version'],'enabled':True})
 print('Reactivated 50 retained local test identities; current shared policies saved; no data preload repeated.')

if __name__=='__main__':main()
