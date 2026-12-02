"""Move mobile shortcuts into portal content using audited, existing configuration."""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
from fixture_cleanup import rows
LOCAL=ROOT/'.local/mobile-portal-shortcuts-20261117'
OUT=ROOT/'docs/verification/engines-full-regression-20261117'

def main():
 LOCAL.mkdir(exist_ok=True)
 receipt_path=LOCAL/'receipt.json'
 receipt=json.loads(receipt_path.read_text('utf8')) if receipt_path.exists() else {}
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
 allowed_path=OUT/'authorized-config-changes.json'
 allowed=json.loads(allowed_path.read_text('utf8'))
 baseline=json.loads((ROOT/'.local/engines-full-regression-baseline.json').read_text('utf8'))
 for meta in req('GET','/admin/portals?pageSize=100')['items']:
  pid=meta['id']
  if pid in receipt and receipt[pid].get('published'):continue
  before=req('GET','/admin/portals/'+pid);cfg=deepcopy(before['configuration'])
  if not meta['enabled']:continue
  if pid not in receipt:
   old_hash=rows(f"SELECT md5(to_jsonb(t)::text) AS hash FROM portal_template t WHERE id='{pid}'")[0]['hash']
   assert old_hash==allowed.get('portal_template',{}).get(pid,baseline['portal_template'].get(pid)),'Portal changed since original baseline: '+pid
   released=rows(f"SELECT configuration FROM portal_release WHERE template_id='{pid}' AND version={before['publishedVersion']}")[0]['configuration']
   if isinstance(released,str):released=json.loads(released)
   assert cfg==released,'Unpublished edits must be preserved: '+pid
   for page in cfg['pages']:
    widgets=sorted([w for w in cfg['widgets'] if w.get('pageId')==page['id'] and w.get('mobileVisible',True)],key=lambda w:w.get('mobileOrder',0))
    if not widgets:continue
    # Only change a leading shortcut block; retain all other administrator ordering.
    if widgets[0]['type'] in ['apps','links'] and len(widgets)>1:
     shortcut=widgets.pop(0)
     index=2 if widgets[0]['type']=='carousel' and len(widgets)>1 else 1
     widgets.insert(index,shortcut)
     for i,w in enumerate(widgets):w['mobileOrder']=i
    for w in widgets:
     if w['type']=='apps':w.setdefault('appearance',{})['mobileMenuLimit']=4
   if cfg==before['configuration']:continue
   # Verify PC appearance, data sources, permissions, titles and membership are untouched.
   def without_mobile(c):
    x=deepcopy(c)
    for w in x['widgets']:
     w.pop('mobileOrder',None)
     if 'appearance' in w:w['appearance'].pop('mobileMenuLimit',None)
    return x
   assert without_mobile(cfg)==without_mobile(before['configuration'])
   receipt[pid]=dict(before=before,configuration=cfg,beforeHash=old_hash)
   receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
  entry=receipt[pid]
  assert before==entry.get('saved',entry['before']),'Concurrent portal edit detected'
  if not entry.get('saved'):
   entry['saved']=req('PUT','/admin/portals/'+pid,dict(version=before['version'],configuration=entry['configuration']))
   receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
  entry['published']=req('POST','/admin/portals/'+pid+'/publish',dict(version=entry['saved']['version']))
  entry['afterHash']=rows(f"SELECT md5(to_jsonb(t)::text) AS hash FROM portal_template t WHERE id='{pid}'")[0]['hash']
  allowed.setdefault('portal_template',{})[pid]=entry['afterHash']
  allowed_path.write_text(json.dumps(allowed,indent=2),'utf8')
  receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
  print(meta['name']+' mobile configuration published V'+str(entry['published']['publishedVersion']),flush=True)
 proof=[dict(id=pid,name=e['before']['configuration']['name'],beforeVersion=e['before']['publishedVersion'],afterVersion=e['published']['publishedVersion'],changedWidgets=[dict(id=w['id'],mobileOrder=w.get('mobileOrder'),mobileMenuLimit=w.get('appearance',{}).get('mobileMenuLimit')) for w in e['configuration']['widgets'] if w!=next(old for old in e['before']['configuration']['widgets'] if old['id']==w['id'])],afterHash=e['afterHash']) for pid,e in receipt.items() if e.get('published')]
 (OUT/'mobile-portal-configuration.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf8')

if __name__=='__main__':main()
