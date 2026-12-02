"""Explicit local upgrade of the CEO layout; never run on application startup."""
import sys,json,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call

def main():
 a=login('admin')
 def req(method,path,data=None):
  r=call(a,method,'/api'+path,**({'json':data} if data is not None else {}));r.raise_for_status();return r.json()
 rows=req('GET','/admin/portals?pageSize=1000')['items'];ceo=next(r for r in rows if r.get('preset_key')=='ceo');p=req('GET','/admin/portals/'+ceo['id'])
 if p['configuration'].get('dashboard',{}).get('enabled'):
  print('CEO already uses the configurable dashboard; existing user edits preserved.');return
 backup=ROOT/'.local'/('ceo-before-dashboard-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json');backup.write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf8')
 config=req('GET','/admin/portals/executive-preset')
 for key in ['name','audience','priority','isDefault','autoAssign']:config[key]=p['configuration'][key]
 p=req('PUT','/admin/portals/'+p['id'],dict(version=p['version'],configuration=config));p=req('POST','/admin/portals/'+p['id']+'/publish',dict(version=p['version']))
 out=dict(id=p['id'],publishedVersion=p['publishedVersion'],tabs=len(config['pages']),widgets=len(config['widgets']),previousReleaseRetained=True)
 (ROOT/'docs/verification/executive-dashboard/installation.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps(out))
if __name__=='__main__':main()
