"""Recycle only reviewed, already-disabled test identities; retain business/audit references."""
import json,re
from pathlib import Path
import configure_research as b
ROOT=b.ROOT;REVIEW=ROOT/'.local/hr-system-20261117';OUT=ROOT/'docs/verification/hr-suite-20261117';OUT.mkdir(parents=True,exist_ok=True)
def main():
 b.a=b.login('admin');r=b.request
 planned=json.loads((REVIEW/'disabled-account-review.json').read_text('utf-8'));sources=json.loads((REVIEW/'account-cleanup-sources.json').read_text('utf-8'))
 # This exact ID is registered by the reference-operations fixture's unique namespace.
 sources['ref_e7832ee2_u']='.local/fixture-cleanup-1014a009-2784-4422-a21a-e1ec6b464a8d.registered.json + tests/model_reference_operations_acceptance.py'
 oa=json.loads((ROOT/'.local/oa-directory-import-20261110/import-manifest.json').read_text('utf-8'));protected={'admin','信息专员'}
 for u in oa['users']:
  if isinstance(u,str):protected.add(u)
  elif isinstance(u,dict):protected.add(u.get('username',''))
 output=[]
 for entry in planned:
  user=entry['username'];name=entry['display_name']
  assert user not in protected and not entry['enabled'] and user in sources
  assert re.search(r'验收|TEST|VERIFY|演示|体验员工|^ref_[a-f0-9]{8}$|^UI[a-f0-9]+已修改员工|^DIR[a-f0-9]+并发',name),user
  users=r('GET','/admin/lists/users?q='+user+'&pageSize=1000')['items'];current=next((u for u in users if u['username']==user),None)
  if current is None:continue
  assert not current['enabled'],user
  try:r('DELETE','/admin/users/'+user+'?version='+str(current['version']));output.append({'username':user,'status':'RECYCLED','source':sources[user]})
  except Exception as e:output.append({'username':user,'status':'BLOCKED','reason':str(e)})
  (OUT/'account-cleanup.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),'utf-8')
  if len(output)%50==0:print('Recycled',sum(x['status']=='RECYCLED' for x in output),flush=True)
 print('Account cleanup:',len(output),'processed; blocked',sum(x['status']=='BLOCKED' for x in output),flush=True)
if __name__=='__main__':main()
