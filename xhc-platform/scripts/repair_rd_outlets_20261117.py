"""Explicit user-authorized normal/urgent outlet repair. Never replay over later edits."""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
from fixture_cleanup import rows

def main():
 receipt=ROOT/'.local/rd-outlet-repair-20261117.json'
 if receipt.exists():raise RuntimeError('Already applied; inspect receipt, do not overwrite later edits')
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:500]);return r.json()
 old=req('GET','/admin/flow-designs/rd_initiation');active=req('GET','/admin/flow-designs/rd_initiation/versions/'+str(old['published_version']))
 assert old['published_version']==10 and old['definition']==active['definition'],'Formal draft changed since review'
 (ROOT/'.local/rd-outlets-before-20261117.json').write_text(json.dumps(old,ensure_ascii=False,indent=2),'utf8')
 d=deepcopy(old['definition']);urgent='na22865be05a6'
 assert {n['id'] for n in d['nodes']}=={'nreview',urgent}
 for n in d['nodes']:
  if n['id']==urgent:n['name']='加急插单确认'
 for e in d['connections']:
  if e['id']=='econverted_0':e.update(name='正常项目',condition=dict(field='priority',op='EQ',value='正常项目'))
  elif e['id']=='econverted_1':e.update(name='加急插单',condition=dict(field='priority',op='EQ',value='加急插单'))
  elif e['id']=='econverted_2':e.update(name='插单确认后评估',to='nreview',condition=None)
  elif e['id']=='e10d612acba4e':e.update(name='评估分配完成后归档',to='narchive',condition=None)
 saved=req('PUT','/admin/flow-designs/rd_initiation',dict(version=old['version'],name=old['name'],definition=d))
 published=req('POST','/admin/flow-designs/rd_initiation/publish',dict(version=saved['version']))
 assert published['published_version']==11
 assert req('GET','/admin/flow-designs/rd_initiation/versions/10')==active,'Old immutable release changed'
 proof=dict(beforeVersion=10,afterVersion=11,userAuthorization='User explicitly authorized configuring both missing exit conditions during full regression',connections=d['connections'],afterHash=rows("SELECT md5(to_jsonb(t)::text) AS hash FROM workflow_design t WHERE id='rd_initiation'")[0]['hash'])
 receipt.write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf8')
 out=ROOT/'docs/verification/engines-full-regression-20261117'
 (out/'authorized-config-changes.json').write_text(json.dumps(dict(workflow_design={'rd_initiation':proof['afterHash']}),indent=2),'utf8')
 (out/'rd-outlet-repair.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf8')
 print('Published R&D V11: normal -> evaluation; urgent -> confirmation -> evaluation; both -> archive',flush=True)
if __name__=='__main__':main()
