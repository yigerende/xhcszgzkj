"""Local-only map configuration, provider lookup, permission and audit checks."""
import json
from smoke import ROOT,login,call,check,checks
from audit import sql

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee')
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 old=req('GET','/api/admin/maps');changed=False;saved_rule=None
 def save(enabled):
  nonlocal changed
  now=req('GET','/api/admin/maps');r=req('PUT','/api/admin/maps',dict(version=now['version'],enabled=enabled,qps=now['qps'],clearKey=False));changed=True;return r
 try:
  check('configured secret is only represented by a flag',old['hasKey'] and set(old)=={'provider','enabled','hasKey','qps','version','updatedAt'})
  req('GET','/api/admin/maps',session=e,status=403)
  req('PUT','/api/admin/maps',dict(version=old['version'],enabled=True,qps=2,clearKey=False),e,403)
  req('PUT','/api/admin/maps',dict(version=old['version'],enabled=True,qps=2,key='bad',clearKey=False),status=400)
  req('PUT','/api/admin/maps',dict(version=old['version'],enabled=True,qps=2,clearKey=True),status=400)
  save(False);req('POST','/api/location/reverse',dict(latitude=39.9087,longitude=116.3975),e,503)
  req('PUT','/api/admin/maps',dict(version=old['version'],enabled=True,qps=2,clearKey=False),status=409)
  save(True)
  req('POST','/api/location/reverse',dict(latitude=91,longitude=116),e,400)
  req('POST','/api/location/reverse',dict(latitude=39),e,400)
  point=dict(latitude=39.9087,longitude=116.3975)
  result=req('POST','/api/location/reverse',point,e);check('real provider returns Beijing street address','北京' in result['address'] and len(result['address'])>6)
  cached=req('POST','/api/location/reverse',point,e);check('repeat lookup uses short per-user cache',cached['cached'] and cached['address']==result['address'])
  path='/api/admin/access/resources/location:resolve';saved_rule=req('GET',path);req('PUT',path,{**saved_rule['resource'],'rules':[dict(subjectType='ROLE',subjectId='ADMIN',minLevel=0,maxLevel=100,includeDescendants=False)]})
  req('POST','/api/location/reverse',point,e,403)
  check('credential encrypted at rest',sql("SELECT (secret_cipher IS NOT NULL AND secret_cipher LIKE '%.%')::text FROM map_address_settings")=='true')
  check('successful address lookups and settings writes audited',int(sql("SELECT count(*) FROM audit_event WHERE action='location:resolve' AND outcome='SUCCESS'"))>0 and int(sql("SELECT count(*) FROM audit_event WHERE action='map:save' AND stage='BUSINESS'"))>0)
  details=sql("SELECT string_agg(details::text,'') FROM audit_event WHERE action IN ('location:resolve','map:test','map:save')")
  check('coordinates and addresses omitted from audit details','39.9087' not in details and '116.3975' not in details and result['address'] not in details)
 finally:
  if saved_rule:
   path='/api/admin/access/resources/location:resolve';now=req('GET',path);req('PUT',path,{**now['resource'],'rules':saved_rule['rules']})
  if changed:save(old['enabled'])
  out=ROOT/'docs/verification/map-address';out.mkdir(parents=True,exist_ok=True);(out/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
