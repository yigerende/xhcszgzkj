"""Real HTTP/PostgreSQL document lifecycle and authorization. Retain labelled archived fixtures."""
import io,json,uuid,zipfile,threading,time
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,check,checks
from audit import sql,literal,events
from access_fixtures import revoked_role_permission
OUT=ROOT/'docs/verification/document-center';OUT.mkdir(parents=True,exist_ok=True)

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];docs=[];cats=[]
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,'/api'+path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:print('Unexpected',method,path,r.status_code,r.text[:180])
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def upload(name,data,session=a,status=200):
  r=call(session,'POST','/api/documents/upload',files={'file':(name,data,'application/octet-stream')});check('Upload '+name,r.status_code==status);return r.json()
 def new(file,**extra):
  body=dict(categoryId=cats[0],title='DOC TEST '+tag,fileId=file['id'],description='PRIVATE CONTENT '+tag,tags=['验收'],requestId=str(uuid.uuid4()),note='测试初稿');body.update(extra);d=req('POST','/documents',body);docs.append(d['id']);return d,body
 def rules(user):return [dict(type='USER',id=user,minLevel=0,maxLevel=100,descendants=False)]
 all_rule=[dict(type='ALL',id='*',minLevel=0,maxLevel=100,descendants=False)]
 try:
  for i in range(2):
   c=req('POST','/admin/engine-categories/documents',dict(name='DOC TEST '+tag+' '+str(i),description='隔离验收分类',sortOrder=9999,parentId=cats[0] if cats else None));cats.append(c['id'])
  c=req('GET','/admin/engine-categories/documents/'+cats[0]);req('PUT','/admin/engine-categories/documents/'+cats[0],dict(name=c['name'],description='',sortOrder=9999,parentId=cats[1],version=c['version']),status=400)
  req('DELETE','/admin/engine-categories/documents/'+cats[0]+'?version=1',status=400)
  f=upload('document.txt',b'PRIVATE DOCUMENT BODY '+tag.encode());d,body=new(f);id=d['id'];base='/documents/'+id
  check('Create replay returns same document',req('POST','/documents',body)['id']==id)
  req('POST','/documents',{**body,'title':'other'},status=409)
  req('GET',base,session=e,status=404);req('GET',base+'/preview',session=e,status=404)
  req('GET','/files/'+f['id'],status=404)
  req('POST','/documents',{**body,'requestId':str(uuid.uuid4())},status=400)
  check('Safe text preview',req('GET',base+'/preview')['text'].endswith(tag))
  scope=dict(version=d['version'],audience=all_rule,editors=rules('admin'),downloaders=rules('admin'))
  d=req('PUT',base+'/scope',scope);req('GET',base,session=e,status=404)
  d=req('POST',base+'/publish',dict(version=d['version']));check('Published reader sees correct version',req('GET',base,session=e)['revision']==1)
  req('GET',base+'/content?download=true',session=e,status=404)
  req('PUT',base,dict(version=d['version'],**{k:v for k,v in body.items() if k!='requestId'}),session=e,status=404)
  check('Reader content accessible without download grant',req('GET',base+'/preview',session=e)['kind']=='text')
  f2=upload('revision.txt',b'SECOND PRIVATE REVISION');d=req('PUT',base,dict(version=d['version'],categoryId=cats[1],title='UNPUBLISHED '+tag,description='',tags=['新版本'],fileId=f2['id'],note='第二稿'))
  check('Readers keep published snapshot during edits',req('GET',base,session=e)['title']==body['title'])
  req('GET',base+'?revision=2',session=e,status=404);req('GET',base+'/preview?revision=2',session=e,status=404)
  check('Draft history hidden',req('GET',base+'/versions',session=e)['total']==1)
  req('PUT',base,dict(version=1,categoryId=cats[0],title='stale',fileId=f2['id']),status=409)
  d=req('POST',base+'/publish',dict(version=d['version']));check('Published history accessible',req('GET',base+'/versions',session=e)['total']==2)
  d=req('POST',base+'/restore-version',dict(version=d['version'],revision=1));check('Restore creates revision, preserves publication',d['revision']==3 and d['published_revision']==2)
  check('Immutable old content',req('GET',base+'/preview?revision=1')['text'].endswith(tag))
  scope.update(version=d['version'],audience=rules('admin'));d=req('PUT',base+'/scope',scope);req('GET',base,session=e,status=404);req('GET',base+'/versions',session=e,status=404)
  check('Revoked doc excluded from search',req('GET','/documents?q='+tag,session=e)['total']==0)
  # ADMIN is not a document-scope bypass.
  ef=upload('employee.txt',b'employee private',session=e);ed=req('POST','/documents',dict(categoryId=cats[1],title='EMPLOYEE PRIVATE '+tag,fileId=ef['id'],requestId=str(uuid.uuid4())),session=e);docs.append(ed['id']);req('GET','/documents/'+ed['id'],status=404)
  # Editors must retain functional write rights to read unpublished drafts.
  with revoked_role_permission(sql,'EMPLOYEE','documents:write'):req('GET','/documents/'+ed['id'],session=e,status=404)
  req('POST','/documents/'+ed['id']+'/state',dict(version=ed['version'],action='archive'),session=e)
  for i in range(11):
   fixture=upload('page.txt',b'pagination');extra,_=new(fixture,title='PAGE '+tag+' '+str(i),categoryId=cats[1])
  p1=req('GET','/documents?q=PAGE%20'+tag);p2=req('GET','/documents?q=PAGE%20'+tag+'&page=2');check('True pagination and no duplicate rows',p1['total']==11 and len(p1['items'])==10 and len(p2['items'])==1 and p1['items'][0]['id']!=p2['items'][0]['id'])
  for size in [10,50,100,1000]:check('Page size '+str(size),req('GET','/documents?pageSize='+str(size))['pageSize']==size)
  req('GET','/documents?pageSize=20',status=400)
  check('Recursive category filter',req('GET','/documents?categoryId='+cats[0]+'&q=PAGE%20'+tag)['total']==11)
  req('PUT',base+'/favorite',dict(favorite=True));check('Favorite list',any(r['id']==id for r in req('GET','/documents?view=favorites')['items']))
  # Simultaneous writes use object version, not last-write-wins.
  current=req('GET',base);payload=dict(version=current['version'],categoryId=cats[1],title='Race '+tag,fileId=f2['id'])
  with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(lambda _:call(a,'PUT','/api'+base,json=payload),range(2)))
  check('Competing edit serialized',sorted(r.status_code for r in responses)==[200,409]);d=req('GET',base)
  sql("CREATE FUNCTION doc_test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.action='document:save' AND NEW.stage='BUSINESS' THEN RAISE EXCEPTION 'audit injected'; END IF; RETURN NEW; END $$; CREATE TRIGGER doc_test_fail BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION doc_test_fail();")
  try:req('PUT',base,{**payload,'version':d['version']},status=503)
  finally:sql('DROP TRIGGER doc_test_fail ON audit_event; DROP FUNCTION doc_test_fail()')
  check('Audit failure rolls back new version',req('GET',base)['version']==d['version'])
  d=req('POST',base+'/state',dict(version=d['version'],action='archive'));req('GET',base+'/preview',status=404);check('Trash retains version history',req('GET',base+'/versions')['total']>=4)
  d=req('POST',base+'/state',dict(version=d['version'],action='restore'));check('Restored snapshot still available',req('GET',base)['published_revision']==2)
  # OOXML previews return plain data, no macro/external code execution.
  def zipdata(entries):
   b=io.BytesIO()
   with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
    for k,v in entries.items():z.writestr(k,v)
   return b.getvalue()
  word=zipdata({'word/document.xml':'<w:document xmlns:w="urn:test"><w:body><w:p><w:r><w:t>企业文档预览</w:t></w:r></w:p></w:body></w:document>'})
  wd,_=new(upload('preview.docx',word));check('Word content preview',req('GET','/documents/'+wd['id']+'/preview')['paragraphs']==['企业文档预览'])
  sheet=zipdata({'xl/worksheets/sheet1.xml':'<worksheet><sheetData><row><c r="A1" t="inlineStr"><is><t>库存</t></is></c><c r="C1"><v>123</v></c></row></sheetData></worksheet>'})
  xd,_=new(upload('preview.xlsx',sheet));check('Excel preserves blank columns',req('GET','/documents/'+xd['id']+'/preview')['sheets'][0]['rows'][0]==['库存','','123'])
  malicious=zipdata({'word/document.xml':'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///C:/Windows/win.ini">]><x>&e;</x>'});md,_=new(upload('malicious.docx',malicious));req('GET','/documents/'+md['id']+'/preview',status=400)
  upload('wrong.pdf',b'not a pdf',status=400);upload('../path.txt',b'no',status=400)
  r=call(a,'GET','/api'+base);ev=events(r);check('Document reads classified and audited',any(x['action']=='document:read' for x in ev));check('No private content in generic audit',tag not in json.dumps(ev))
  req('POST',base+'/links',dict(version=d['version'],kind='FLOW',targetId=str(uuid.uuid4())),status=404)
  (OUT/'fixtures.json').write_text(json.dumps({'document':id,'categories':cats,'documents':docs,'tag':tag},indent=2),'utf8')
 finally:
  for id in docs:
   session=e if 'ed' in locals() and id==ed['id'] else a
   r=call(session,'GET','/api/documents/'+id)
   if r.status_code==200 and not r.json()['archived']:call(session,'POST','/api/documents/'+id+'/state',json={'version':r.json()['version'],'action':'archive'})
  (OUT/'acceptance.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print('Document checks:',len(checks))
if __name__=='__main__':main()
