"""Opt the company portal into the generic mobile editorial layout; preserve live content."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110'
PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'

def main():
    receipt=LOCAL/'company-mobile-receipt.json'
    if receipt.exists():print('Mobile layout already published; preserve subsequent edits');return
    a=login('admin')
    def req(m,p,b=None):
        r=call(a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==200,(p,r.status_code);return r.json()
    before=req('GET','/admin/portals/'+PID)
    (LOCAL/'company-mobile-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf-8')
    c=before['configuration'];assert len(next(w for w in c['widgets'] if w['type']=='carousel')['slides'])==4
    c['mobileLayout']='company'
    p=req('PUT','/admin/portals/'+PID,dict(version=before['version'],configuration=c))
    p=req('POST','/admin/portals/'+PID+'/publish',dict(version=p['version']))
    receipt.write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8')
    (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(p['configuration'],ensure_ascii=False,indent=2),'utf-8')
    print('Published company mobile layout V'+str(p['publishedVersion']))

if __name__=='__main__':main()
