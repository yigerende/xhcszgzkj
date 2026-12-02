"""Undo only this turn's visual publication, preserving subsequent edits by exact-version checks."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/refined-interface-20261110'
def equivalent(current,before):
 if isinstance(current,dict) and isinstance(before,dict):
  return all(k in current and equivalent(current[k],v) for k,v in before.items()) and all(k in before or (k=='kpiLayout' and v=='cards') or (k=='stageOrder' and v==[]) or (k in ('motion','scopeEnabled') and v is False) or (k=='standalone' and v is True) or (k=='placement' and v=='inline') for k,v in current.items())
 if isinstance(current,list) and isinstance(before,list):return len(current)==len(before) and all(equivalent(a,b) for a,b in zip(current,before))
 return current==before
def main():
 a=login('admin');out=[]
 def req(m,p,b=None):
  r=call(a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==200,(p,r.status_code);return r.json()
 for f in LOCAL.glob('*-receipt.json'):
  if f.name.startswith(('brand','rollback')):continue
  saved=json.loads(f.read_text('utf-8'));pid=saved['id'];target=LOCAL/('rollback-'+pid+'-receipt.json')
  if target.exists():out.append(json.loads(target.read_text('utf-8')));continue
  before=json.loads((LOCAL/(pid+'-before.json')).read_text('utf-8'));now=req('GET','/admin/portals/'+pid)
  if equivalent(now['configuration'],before['configuration']) and now['publishedVersion']==saved['publishedVersion']+1:p=now
  else:
   assert now['version']==saved['version'] and now['configuration']==saved['configuration'],'Concurrent edit preserved: '+pid
   p=req('PUT','/admin/portals/'+pid,dict(version=now['version'],configuration=before['configuration']))
   p=req('POST','/admin/portals/'+pid+'/publish',dict(version=p['version']))
  assert equivalent(p['configuration'],before['configuration'])
  target.write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8');out.append(p)
  print('Restored '+p['configuration']['name']+' V'+str(p['publishedVersion']),flush=True)
 company=next(p for p in out if p['id']=='3efd873f-ec36-48b8-aee7-908d0c9b0fdf')
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(company['configuration'],ensure_ascii=False,indent=2),'utf-8')
 result=dict(reason='User rejected latest broad style change and requested restoration',portals=[dict(id=p['id'],name=p['configuration']['name'],publishedVersion=p['publishedVersion'],restoredExactly=True) for p in out],historyPreserved=len(next(w for w in company['configuration']['widgets'] if w['type']=='timeline')['milestones']))
 (ROOT/'docs/verification/flow-density-research/style-restoration.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
 print('Exact restoration complete; '+str(len(out))+' portals')
if __name__=='__main__':main()
