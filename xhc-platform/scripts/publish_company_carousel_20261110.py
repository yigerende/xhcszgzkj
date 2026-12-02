"""Publish user-approved original 3D artwork via normal portal/file configuration."""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110';PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
def main():
 receipt=LOCAL/'company-carousel-art-receipt.json'
 if receipt.exists():print('Published artwork exists; preserve configuration');return
 a=login('admin')
 def req(m,p,b=None):
  r=call(a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==200,(p,r.status_code,r.text[:250]);return r.json()
 before=req('GET','/admin/portals/'+PID);(LOCAL/'company-carousel-art-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf-8')
 c=before['configuration'];w=next(x for x in c['widgets'] if x['id']=='company_hero');assert not w['slides'],'Existing content appeared; preserve and review'
 specs=[('power-chip','以芯为源，驱动前行','电源方案 · 芯片选型 · 应用支持','POWER SOLUTIONS'),('power-applications','连接多元电源应用','快充、照明与电源应用，从方案走向落地','POWER APPLICATIONS'),('research-collaboration','让研发协同更进一步','连接需求、研发与验证，让每一次交付有据可循','RESEARCH & COLLABORATION'),('business-network','连接业务，协同向前','让客户、研发与供应链，在同一工作空间紧密协作','CONNECTED WORKPLACE')]
 files=[]
 for name,title,subtitle,eyebrow in specs:
  path=ROOT/'design/company-carousel-20261110/images'/(name+'.jpg');data=path.read_bytes()
  r=call(a,'POST','/api/files',files={'file':('xhc-'+name+'.jpg',data,'image/jpeg')});assert r.status_code==200;r=r.json();files.append(dict(id=r['id'],path=str(path.relative_to(ROOT)),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
  w['slides'].append(dict(title=title,subtitle=subtitle,eyebrow=eyebrow,imageId=r['id'],menuId='',style='blue'))
  (LOCAL/'company-carousel-art-uploads.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),'utf-8')
 w.update(autoplay=True,interval=7,height=338)
 next(x for x in c['widgets'] if x['id']=='announcements')['height']=338
 c['navigation']['showEntries']=False
 next(x for x in c['widgets'] if x['id']=='services')['appearance']['mobileMenuLimit']=4
 now=req('GET','/admin/portals/'+PID);assert now['version']==before['version'],'Concurrent portal edit preserved'
 p=req('PUT','/admin/portals/'+PID,dict(version=now['version'],configuration=c));p=req('POST','/admin/portals/'+PID+'/publish',dict(version=p['version']))
 receipt.write_text(json.dumps(dict(portal=p,assets=files),ensure_ascii=False,indent=2),'utf-8')
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(p['configuration'],ensure_ascii=False,indent=2),'utf-8')
 (ROOT/'design/company-carousel-20261110/assets.json').write_text(json.dumps(dict(method='original-threejs-3d-render',resolution=[2400,960],reference='Composition and industry direction only; no BPS brand or reference pixels used',assets=files),ensure_ascii=False,indent=2),'utf-8')
 print('Published company carousel V'+str(p['publishedVersion'])+'; 4 original images, '+str(sum(f['bytes'] for f in files))+' bytes total')
if __name__=='__main__':main()
