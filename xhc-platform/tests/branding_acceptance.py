"""Local brand configuration checks; restores prior settings, keeps immutable audit evidence."""
import json,base64,struct,zlib
from smoke import ROOT,login,call,client,check,checks
from audit import sql,events
OUT=ROOT/'docs/verification/branding';OUT.mkdir(parents=True,exist_ok=True)
KEYS=['assistantName','assistantMark','assistantTheme','assistantMotion','faviconMark','faviconTheme']
def png():
 def chunk(kind,data):return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',2,2,8,6,0,0,0))+chunk(b'IDAT',zlib.compress((b'\0'+bytes([12,110,172,255])*2)*2))+chunk(b'IEND',b'')
def dataurl(raw):return 'data:image/png;base64,'+base64.b64encode(raw).decode()
def main():
 check('Isolated local database',sql('SELECT current_database()')=='xhc_enterprise')
 admin=login('admin');employee=login('employee');anon=client();old=call(admin,'GET','/api/admin/branding').json();last=old['version'];changed=False
 original_uploads={k+'Upload':dataurl(call(anon,'GET',old[k+'ImageUrl']).content) for k in ['assistant','favicon'] if old[k+'ImageUrl']}
 body=dict(version=last,settings={k:old[k] for k in KEYS})
 try:
  r=call(anon,'GET','/api/branding');check('Public brand metadata contains only display configuration',r.status_code==200 and set(r.json())==set(KEYS+['version','assistantImageUrl','faviconImageUrl']))
  r=call(anon,'GET','/api/branding/favicon');check('Anonymous browser icon renders',r.status_code==200 and r.headers['Content-Type'].startswith(('image/svg+xml','image/png')))
  check('Anonymous brand write denied',call(anon,'PUT','/api/admin/branding',json=body).status_code in [401,403])
  check('Ordinary employee cannot modify branding',call(employee,'PUT','/api/admin/branding',json=body).status_code==403)
  denied=client();denied.cookies.update(admin.cookies);check('Brand save requires CSRF',call(denied,'PUT','/api/admin/branding',json=body).status_code==403)
  check('Forged asset pointer rejected',call(admin,'PUT','/api/admin/branding',json={**body,'settings':{**body['settings'],'assistantImageHash':'forged'}}).status_code==400)
  check('SVG upload rejected',call(admin,'PUT','/api/admin/branding',json={**body,'assistantUpload':'data:image/svg+xml;base64,PHN2Zy8+'}).status_code==400)
  r=call(admin,'PUT','/api/admin/branding',json={**body,'settings':{**body['settings'],'assistantName':'芯华超品牌验收','assistantMotion':False},'assistantUpload':dataurl(png()),'faviconUpload':dataurl(png())});assert r.status_code==200,r.text
  changed=True;current=r.json();last=current['version'];check('Name motion and both images saved',last==old['version']+1 and not current['assistantMotion'] and bool(current['assistantImageUrl']) and bool(current['faviconImageUrl']))
  check('Brand save has business audit',any(e['stage']=='BUSINESS' and e['action']=='branding:save' for e in events(r)))
  image=call(anon,'GET',current['assistantImageUrl']);check('Uploaded image is normalized to a static 256-square PNG',image.status_code==200 and image.headers['Content-Type'].startswith('image/png') and struct.unpack('!II',image.content[16:24])==(256,256))
  check('Custom favicon serves raster PNG',call(anon,'GET','/api/branding/favicon').headers['Content-Type'].startswith('image/png'))
  check('Stale configuration cannot overwrite',call(admin,'PUT','/api/admin/branding',json=body).status_code==409)
  check('Unknown image slots inaccessible',call(anon,'GET','/api/branding/images/unpublished.png').status_code==404)
  sql("CREATE FUNCTION branding_audit_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='branding:save' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'isolated branding audit fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER branding_audit_fault BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION branding_audit_fault()")
  try:
   r=call(admin,'PUT','/api/admin/branding',json={'version':last,'settings':body['settings'],'clearAssistantImage':True,'clearFaviconImage':True})
   check('Audit failure rolls back brand change',r.status_code==503 and call(admin,'GET','/api/admin/branding').json()==current)
  finally:sql('DROP TRIGGER IF EXISTS branding_audit_fault ON audit_event; DROP FUNCTION IF EXISTS branding_audit_fault()')
 finally:
  if changed:
   now=call(admin,'GET','/api/admin/branding').json();assert now['version']==last,'Concurrent administrator update: do not overwrite'
   r=call(admin,'PUT','/api/admin/branding',json={**body,'version':last,**original_uploads,'clearAssistantImage':not bool(old['assistantImageUrl']),'clearFaviconImage':not bool(old['faviconImageUrl'])});assert r.status_code==200,r.text
   restored=r.json();check('Original brand restored after checks',all(restored[k]==old[k] for k in KEYS+['assistantImageUrl','faviconImageUrl']))
   if not old['assistantImageUrl']:check('Retired test asset no longer publicly reachable',call(anon,'GET','/api/branding/images/assistant.png').status_code==404)
  (OUT/'acceptance.json').write_text(json.dumps({'checks':checks,'restored':True,'noBusinessFixturesCreated':True},ensure_ascii=False,indent=2),'utf-8')
if __name__=='__main__':main()
