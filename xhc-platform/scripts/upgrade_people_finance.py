"""Reviewed, append-only v2 configuration upgrade; protects user-edited drafts."""
import json
from pathlib import Path
from copy import deepcopy
import configure_people_finance as pf
base=pf.base;req=pf.req
ROOT=pf.ROOT
M=ROOT/'configurations/people-finance/continuity.json'
def main():
 base.a=base.login('admin');base.UPGRADE=True
 m=json.loads(M.read_text('utf-8'))
 # Check every existing draft before making the first change.
 for kind,items,prop in [('models',m['models'],'schema'),('flow-designs',m['flows'],'definition')]:
  for item in items:
   old=req('GET','/admin/'+kind+'/'+item['id'])
   if base.state.get(kind+':'+item['id'])!=base.fingerprint(old[prop]):raise RuntimeError('User-edited definition preserved: '+item['id'])
 for item in m['models']:
  old=req('GET','/admin/models/'+item['id']);r=base.install_definition('models',item,old['category_id'])
  if r['published_version']!=2:raise RuntimeError('Unexpected version; review cross-model pins: '+item['id'])
  print('Model upgraded:',item['id'],flush=True)
 for action in m['actions']:
  path='/admin/business-actions';existing=req('GET',path+'?modelId='+action['modelId']+'&modelVersion=2');old=next((x for x in existing if x['id']==action['id']),None)
  if old is None:old=req('POST',path,{k:action[k] for k in ['id','name','modelId','modelVersion','definition']})
  if base.fingerprint(old['definition'])!=base.fingerprint(action['definition']):raise RuntimeError('Action edited, preserved: '+action['id'])
  if not old['published_version']:req('POST',path+'/'+action['id']+'/publish',{'version':old['version']})
  pf.grant('action:'+action['id']+':execute',action['roles'],True)
 for item in m['flows']:
  old=req('GET','/admin/flow-designs/'+item['id']);base.install_definition('flow-designs',item,old['category_id']);print('Flow upgraded:',item['id'],flush=True)
 # Payroll can query staff membership, never private HR fields or permissions configuration.
 pf.grant('model:hr_profile:read',['ADMIN','EMPLOYEE',*json.loads(pf.MANIFEST.read_text('utf-8'))['roles']],True)
 pf.scope('hr_profile','read','ALL',['ADMIN','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER','PEOPLE_EXECUTIVE','PAYROLL_OPERATOR','PAYROLL_REVIEW'])
 # Add these roles to the existing all-scope rule even if the v1 receipt already contains it.
 key='scope:hr_profile:read:ALL:'+base.fingerprint({})[:10]
 resource=base.state[key];base.state.pop('grant:'+resource,None);pf.grant(resource,['ADMIN','HR_OPERATOR','HR_REVIEW','TRAINING_MANAGER','PEOPLE_EXECUTIVE','PAYROLL_OPERATOR','PAYROLL_REVIEW'],True)
 base.state['continuityVersion']=2;base.state['continuityHash']=base.fingerprint(m);base.state['modelVersions'].update({x['id']:2 for x in m['models']});base.persist()
 print('Continuity v2 installed; no live business data seeded.')
if __name__=='__main__':main()
