"""Install the five approved portals using the audited, idempotent admin command."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT,login,call

if __name__=='__main__':
 a=login('admin');r=call(a,'POST','/api/admin/portals/initialize');r.raise_for_status()
 (ROOT/'.local/portal-presets-receipt.json').write_text(json.dumps(r.json(),ensure_ascii=False,indent=2),encoding='utf8')
 print('Created:',len(r.json()['created']),'Preserved:',len(r.json()['retained']))
