"""REJECTED 2026-11-10: user requested restoration. Historical evidence only; do not run."""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/refined-interface-20261110';LOCAL.mkdir(exist_ok=True)
COMPANY='3efd873f-ec36-48b8-aee7-908d0c9b0fdf';CEO='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
def main():
 raise SystemExit("Rejected visual redesign; baseline restored. This installer is permanently disabled.")
 a=login('admin')
 def req(m,p,b=None):
  r=call(a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==200,(p,r.status_code,r.text[:180]);return r.json()
 if not (LOCAL/'brand-receipt.json').exists():
  before=req('GET','/admin/branding');(LOCAL/'brand-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf-8')
  settings={k:before[k] for k in ['assistantName','assistantMark','assistantTheme','assistantMotion','faviconMark','faviconTheme']};settings['interfaceStyle']='REFINED'
  result=req('PUT','/admin/branding',dict(version=before['version'],settings=settings));(LOCAL/'brand-receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
 assets=[]
 if (LOCAL/'art-uploads.json').exists():assets=json.loads((LOCAL/'art-uploads.json').read_text('utf-8'))
 else:
  for name in ['power-chip','power-applications','research-collaboration','business-network']:
   path=ROOT/'design/company-carousel-20261110-v2/images'/(name+'.jpg');data=path.read_bytes();r=call(a,'POST','/api/files',files={'file':('xhc-studio-'+name+'.jpg',data,'image/jpeg')});assert r.status_code==200
   assets.append(dict(id=r.json()['id'],name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
  (LOCAL/'art-uploads.json').write_text(json.dumps(assets,ensure_ascii=False,indent=2),'utf-8')
 report=[]
 for item in req('GET','/admin/portals?pageSize=100')['items']:
  pid=item['id'];receipt=LOCAL/(pid+'-receipt.json')
  if receipt.exists():report.append(json.loads(receipt.read_text('utf-8')));continue
  p=req('GET','/admin/portals/'+pid);c=p['configuration']
  if not p['publishedVersion']:continue
  (LOCAL/(pid+'-before.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8')
  c['background']='#f5f5f7';c['gap']=18;c['banner']['style']='executive' if pid==CEO else 'editorial'
  c['banner']['density']='slim'
  for page in c['pages']:
   ws=[w for w in c['widgets'] if w['pageId']==page['id']]
   kpis=[w for w in ws if w['type']=='kpi'];main=next((w for w in ws if w['type'] in ['records','crmRecords','trend']),None)
   for w in ws:
    ap=w.setdefault('appearance',{});ap['emphasis']='primary' if w is main or (kpis and w is kpis[0]) else 'standard'
    ap['accent']={'calendar':'#8b73a8','work':'#4f78b0','records':'#607d92','crmRecords':'#548e85','notices':'#7b869b','trend':'#487e9a','composition':'#8c799f','risks':'#b8894f'}.get(w['type'],'#3563e9')
    if w['type'] in ['work','calendar']:w['tone']='soft'
  if pid==COMPANY:
   hero=next(w for w in c['widgets'] if w['type']=='carousel');hero['carouselLayout']='split';hero['height']=350
   titles=['让每一份电能，\n发挥更多可能','连接日常，\n也连接未来','从想法，\n到可靠的方案','让协作，\n成为向前的力量']
   for i,s in enumerate(hero['slides']):s['imageId']=assets[i]['id'];s['title']=titles[i]
   next(w for w in c['widgets'] if w['id']=='announcements')['height']=350
  saved=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=c));published=req('POST','/admin/portals/'+pid+'/publish',dict(version=saved['version']))
  receipt.write_text(json.dumps(published,ensure_ascii=False,indent=2),'utf-8');report.append(published)
  print('Published '+c['name']+' V'+str(published['publishedVersion']),flush=True)
 (ROOT/'configurations/refined-interface-20261110.json').write_text(json.dumps(dict(interfaceStyle='REFINED',portals=[dict(id=p['id'],publishedVersion=p['publishedVersion'],configuration=p['configuration']) for p in report],assets=assets),ensure_ascii=False,indent=2),'utf-8')
 company=next(p for p in report if p['id']==COMPANY)
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(company['configuration'],ensure_ascii=False,indent=2),'utf-8')
 (ROOT/'design/company-carousel-20261110-v2/assets.json').write_text(json.dumps(dict(method='original-threejs-studio-still-life',resolution=[2000,1200],assets=assets),ensure_ascii=False,indent=2),'utf-8')
 print('Complete: '+str(len(report))+' portal configurations; '+str(sum(x['bytes'] for x in assets))+' artwork bytes')
if __name__=='__main__':main()
