"""Six live scopes, security boundaries, protected downloads and authorized record links."""
import json,uuid
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
OUT=ROOT/'docs/verification/document-center'
def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');doc=None;position=None;saved=None
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}));check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 rule=lambda kind,id,lo=0,hi=100:dict(type=kind,id=id,minLevel=lo,maxLevel=hi,descendants=False)
 try:
  saved=next(u for u in req('GET','/admin/users') if u['username']=='employee')
  position=req('POST','/admin/positions',dict(name='DOC SCOPE '+uuid.uuid4().hex[:6],orgId=saved['orgId']))
  req('PUT','/admin/access/users/employee',dict(orgId=saved['orgId'],securityLevel=saved['securityLevel'],version=saved['version'],roles=saved['roleIds'],positions=saved['positionIds']+[position['id']]))
  f=call(a,'POST','/api/documents/upload',files={'file':('scope.txt',b'DOC SCOPE SAFE ORIGINAL','text/plain')});check('Scope fixture uploaded',f.status_code==200)
  init=json.loads((ROOT/'.local/document-initialization.json').read_text('utf8'))
  doc=req('POST','/documents',dict(title='DOC SCOPE ACCEPTANCE',categoryId=init['categories']['操作手册'],fileId=f.json()['id'],requestId=str(uuid.uuid4())))
  path='/documents/'+doc['id'];doc=req('POST',path+'/publish',dict(version=doc['version']))
  def scope(rules):
   nonlocal doc
   doc=req('PUT',path+'/scope',dict(version=doc['version'],audience=[rule('USER','admin')]+rules,editors=[rule('USER','admin')],downloaders=rules))
  for kind,id in [('USER','employee'),('ALL','*'),('ROLE','EMPLOYEE'),('POSITION',position['id']),('DEPARTMENT',saved['orgId']),('BRANCH',saved['orgId'])]:
   scope([rule(kind,id)]);req('GET',path,session=e);check(kind+' original download',call(e,'GET','/api'+path+'/content?download=true').content==b'DOC SCOPE SAFE ORIGINAL')
  level=saved['securityLevel'];scope([rule('ALL','*',level,level)]);req('GET',path,session=e)
  scope([rule('ALL','*',0,level-1)] if level>0 else [rule('ALL','*',1,100)]);req('GET',path,session=e,status=404)
  scope([rule('ALL','*')]);fix=json.loads((ROOT/'docs/verification/integration-sync/fixtures.json').read_text('utf8'));rid=sql('SELECT id FROM model_record WHERE model_id='+literal(fix['model'])+" AND owner='admin' ORDER BY created_at LIMIT 1")
  doc=req('POST',path+'/links',dict(version=doc['version'],kind='RECORD',targetId=rid));links=req('GET',path+'/links');check('Authorized record link includes explicit model',links['items'][0]['available'] and ('model='+fix['model'] in links['items'][0]['path'] or '/models/' in links['items'][0]['path']))
  denied=req('GET',path+'/links',session=e)['items'][0];check('Shared doc cannot reveal unavailable linked record',not denied['available'] and 'path' not in denied and rid not in json.dumps(denied))
  doc=req('DELETE',path+'/links/'+links['items'][0]['id']+'?version='+str(doc['version']));check('Unlink removes active association',req('GET',path+'/links')['total']==0)
 finally:
  if doc:
   d=req('GET','/documents/'+doc['id']);req('POST','/documents/'+doc['id']+'/state',dict(version=d['version'],action='archive'))
  if saved:
   now=next(u for u in req('GET','/admin/users') if u['username']=='employee');req('PUT','/admin/access/users/employee',dict(orgId=saved['orgId'],securityLevel=saved['securityLevel'],version=now['version'],roles=saved['roleIds'],positions=saved['positionIds']))
  if position:
   current=next(x for x in req('GET','/admin/positions') if x['id']==position['id']);req('PUT','/admin/positions/'+position['id'],{**current,'enabled':False})
  (OUT/'scope-links.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
