"""Real native document writes, permissions, immutable versions and signed Office boundaries."""
import json,uuid,base64,hmac,hashlib
from pathlib import Path
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
OUT=ROOT/'docs/verification/cloud-documents';OUT.mkdir(parents=True,exist_ok=True)

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');created=[];tag='CLOUD TEST '+uuid.uuid4().hex[:8]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status)
  return r.json()
 def rules(user):return [dict(type='USER',id=user,minLevel=0,maxLevel=100,descendants=False)]
 everyone=[dict(type='ALL',id='*',minLevel=0,maxLevel=100,descendants=False)]
 def change(doc,st,text='保存内容',**extra):
  return dict(epoch=st['epoch'],stepVersion=st['stepVersion'],clientId='api-check',requestId=str(uuid.uuid4()),steps=[dict(stepType='replace',**{'from':1,'to':1,'slice':{'content':[{'type':'text','text':text}]}})],**extra)
 try:
  category=req('GET','/documents/categories')['items'][0]['id'];body=dict(categoryId=category,title=tag,requestId=str(uuid.uuid4()))
  d=req('POST','/documents/native',body);created.append(d['id']);path='/documents/'+d['id'];check('Native type persisted',d['editor_kind']=='NATIVE')
  check('Native create idempotent',req('POST','/documents/native',body)['id']==d['id']);req('POST','/documents/native',{**body,'title':'conflict'},status=409)
  req('GET',path+'/native',session=e,status=404)
  req('PUT',path+'/presence',{'clientId':'api-check'});st=req('GET',path+'/native');b=change(d,st,text='PRIVATE CLOUD CONTENT '+tag);saved=req('POST',path+'/native/steps',b)
  check('Native step committed as immutable version',saved['revision']==2 and saved['stepVersion']==1)
  check('Ambiguous retry returns same saved version',req('POST',path+'/native/steps',b)['revision']==2)
  req('POST',path+'/native/steps',{**b,'requestId':str(uuid.uuid4())},status=409)
  st=req('GET',path+'/native');bad=change(d,st);bad['steps'][0]['slice']['content'][0]['marks']=[{'type':'link','attrs':{'href':'javascript:alert(1)'}}]
  req('POST',path+'/native/steps',bad,status=400);check('Invalid content does not create revision',req('GET',path)['revision']==2)
  d=req('GET',path);d=req('PUT',path+'/scope',dict(version=d['version'],audience=everyone,editors=rules('admin'),downloaders=rules('admin')))
  req('GET',path+'/native',session=e,status=404)
  c=req('POST',path+'/comments',dict(revision=2,body='草稿意见',requestId=str(uuid.uuid4())))
  d=req('POST',path+'/publish',dict(version=d['version']));check('Reader receives native published body',req('GET',path+'/native',session=e)['canEdit'] is False)
  req('GET',path+'/native/steps?epoch='+st['epoch']+'&since=0',session=e,status=404);req('GET',path+'/content?download=true',session=e,status=404)
  check('Published comments visible',req('GET',path+'/comments',session=e)['total']==1)
  st=req('GET',path+'/native');req('POST',path+'/native/steps',change(d,st,text='UNPUBLISHED '));check('Reader remains on released snapshot',req('GET',path+'/native',session=e)['revision']==2)
  req('POST',path+'/comments',dict(revision=3,body='UNPUBLISHED COMMENT',requestId=str(uuid.uuid4())));check('Draft comments hidden from readers',req('GET',path+'/comments',session=e)['total']==1)
  req('POST',path+'/comments/'+c['id'],dict(version=1,action='delete'),session=e,status=404)
  for size in [10,50,100,1000]:check('Real comment pagination '+str(size),req('GET',path+'/comments?pageSize='+str(size))['pageSize']==size)
  req('GET',path+'/comments?pageSize=20',status=400)
  st=req('GET',path+'/native');before=st['revision']
  sql("CREATE FUNCTION cloud_test_audit_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='document:collaborative-save' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'test audit failure'; END IF; RETURN NEW; END $$; CREATE TRIGGER cloud_test_audit_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION cloud_test_audit_fail();")
  try:req('POST',path+'/native/steps',change(d,st,text='ROLLBACK'),status=503)
  finally:sql('DROP TRIGGER cloud_test_audit_fail ON audit_event; DROP FUNCTION cloud_test_audit_fail()')
  after=req('GET',path+'/native');check('Audit failure rolls back document and collaboration counter',after['revision']==before and after['stepVersion']==st['stepVersion'])
  d=req('POST',path+'/restore-version',dict(version=after['version'],revision=1));fresh=req('GET',path+'/native');check('Restore forks collaboration epoch and keeps history',fresh['epoch']!=st['epoch'] and fresh['stepVersion']==0 and fresh['revision']>before)
  req('POST',path+'/native/steps',change(d,st),status=409)
  d=req('PUT',path+'/scope',dict(version=d['version'],audience=rules('admin'),editors=rules('admin'),downloaders=rules('admin')));req('GET',path+'/native',session=e,status=404)
  check('Cloud content excluded from generic audit',sql("SELECT count(*) FROM audit_event WHERE details::text LIKE '%PRIVATE CLOUD CONTENT%' OR changes::text LIKE '%UNPUBLISHED COMMENT%'")=='0')
  req('GET','/documents/office/config',session=e,status=403)
  for kind in ['docx','xlsx','pptx']:
   od=req('POST','/documents/office/create',dict(categoryId=category,title=tag+' '+kind,type=kind,requestId=str(uuid.uuid4())));created.append(od['id']);check('Office template '+kind,od['file_name'].endswith('.'+kind))
   config=req('POST','/documents/office/'+od['id']+'/session',{});cfg=config['config'];check('Signed editor config '+kind,bool(cfg.get('token')) and cfg['document']['permissions']['edit'])
   file_url=cfg['document']['url'];import requests
   response=requests.get(file_url,timeout=10);check('Ticket scoped file fetch '+kind,response.status_code==200 and response.content[:2]==b'PK')
   check('Invalid ticket cannot fetch file',requests.get(file_url+'bad',timeout=10).status_code==404)
   payload=dict(key=cfg['document']['key'],status=6,url='http://127.0.0.1:18190/cache/files/no',users=['admin'],filetype=kind)
   response=requests.post(cfg['editorConfig']['callbackUrl'],json=payload,headers={'Authorization':'Bearer invalid'},timeout=10);check('Unsigned callback rejected',response.status_code==403)
   key=json.loads((ROOT/'.tools/onlyoffice/config/local.json').read_text('utf8'))['services']['CoAuthoring']['secret']['outbox']['string']
   enc=lambda b:base64.urlsafe_b64encode(b).decode().rstrip('=')
   head=enc(b'{"alg":"HS256","typ":"JWT"}');body64=enc(json.dumps(payload,separators=(',',':')).encode());signed=head+'.'+body64;token=signed+'.'+enc(hmac.new(key.encode(),signed.encode(),hashlib.sha256).digest())
   response=requests.post(cfg['editorConfig']['callbackUrl'],json=payload,headers={'Authorization':'Bearer '+token},timeout=10);check('Signed callback cannot fetch another origin',response.status_code==400)
   # Superseded/archived sessions cannot continue fetching source files.
   od=req('POST','/documents/'+od['id']+'/state',dict(version=od['version'],action='archive'));check('Archive revokes existing Office ticket',requests.get(file_url,timeout=10).status_code==404)
  (OUT/'fixtures.json').write_text(json.dumps({'documents':created,'tag':tag},indent=2),'utf8')
 finally:
  for id in created:
   r=call(a,'GET','/api/documents/'+id)
   if r.status_code==200 and not r.json()['archived']:call(a,'POST','/api/documents/'+id+'/state',json={'version':r.json()['version'],'action':'archive'})
  (OUT/'api.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print('Cloud checks',len(checks))
if __name__=='__main__':main()
