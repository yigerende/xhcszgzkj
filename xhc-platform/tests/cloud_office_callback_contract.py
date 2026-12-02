"""Deterministic signed callback contract using only owned files in the local Office cache."""
import base64,hashlib,hmac,io,json,time,uuid,zipfile
from concurrent.futures import ThreadPoolExecutor
import requests
from smoke import ROOT,login,call
OUT=ROOT/'docs/verification/cloud-documents'

def main():
 a=login('admin');id=None;checks=[];cache=ROOT/'.tools/onlyoffice/server/App_Data/cache/files'/('xhc_contract_'+uuid.uuid4().hex);cache.mkdir(parents=True)
 def check(name,ok):assert ok,name;checks.append(name);print('PASS',name,flush=True)
 def request(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 def enc(b):return base64.urlsafe_b64encode(b).decode().rstrip('=')
 try:
  config=json.loads((ROOT/'.tools/onlyoffice/config/local.json').read_text('utf8'));jwt_key=config['services']['CoAuthoring']['secret']['outbox']['string'];link_key=config['storage']['fs']['secretString']
  category=request('GET','/documents/categories')['items'][0]['id'];d=request('POST','/documents/office/create',{'categoryId':category,'title':'Office callback contract','type':'docx','requestId':str(uuid.uuid4())});id=d['id'];session=request('POST','/documents/office/'+id+'/session',{});cfg=session['config']
  content_a=(ROOT/'server/src/main/resources/documents/blank.docx').read_bytes();out=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(content_a)) as original,zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as target:
   for entry in original.infolist():
    value=original.read(entry.filename)
    if entry.filename=='word/document.xml':value=value.replace(b'<w:body>',b'<w:body><w:p><w:r><w:t>Callback version B</w:t></w:r></w:p>')
    target.writestr(entry,value)
  content_b=out.getvalue()
  def payload(value,status=6):
   filename=uuid.uuid4().hex+'.docx';(cache/filename).write_bytes(value);path='/cache/files/'+cache.name+'/'+filename+'/document.docx';expires=str(int(time.time())+300);md5=enc(hashlib.md5((expires+path+link_key).encode()).digest());url='http://127.0.0.1:18180'+path+'?md5='+md5+'&expires='+expires
   fetched=requests.get(url,timeout=10);assert fetched.status_code==200 and fetched.content==value,'Local protected fixture could not be fetched'
   return {'key':cfg['document']['key'],'status':status,'url':url,'users':['admin'],'filetype':'docx','userdata':str(uuid.uuid4())}
  def callback(body):
   unsigned=enc(b'{"alg":"HS256","typ":"JWT"}')+'.'+enc(json.dumps(body,separators=(',',':')).encode());token=unsigned+'.'+enc(hmac.new(jwt_key.encode(),unsigned.encode(),hashlib.sha256).digest())
   r=requests.post(cfg['editorConfig']['callbackUrl'],json=body,headers={'Authorization':'Bearer '+token},timeout=15);return r.status_code
  hashes=[]
  for expected,value in enumerate([content_a,content_b,content_a],start=2):
   b=payload(value);check('Signed content save revision '+str(expected),callback(b)==200);d=request('GET','/documents/'+id);check('Distinct request creates correct revision '+str(expected),d['revision']==expected);hashes.append(d['sha256'])
  check('A to B to identical A is saved, never skipped by historical hash',hashes[0]==hashes[2] and hashes[1]!=hashes[2])
  b=payload(content_b)
  with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(callback,[b,b]))
  check('Concurrent identical callback returns successful replay',codes==[200,200]);check('Concurrent replay creates one version',request('GET','/documents/'+id)['revision']==5)
  b=payload(content_a,2);check('Closing callback commits',callback(b)==200);check('Closing callback retry remains acknowledged',callback(b)==200);check('Closed-session replay does not duplicate version',request('GET','/documents/'+id)['revision']==6)
 finally:
  if id:
   d=request('GET','/documents/'+id);request('POST','/documents/'+id+'/state',{'version':d['version'],'action':'archive'})
  # Delete exactly the files created here, after validating the resolved parent, without recursive deletion.
  expected=(ROOT/'.tools/onlyoffice/server/App_Data/cache/files').resolve();assert cache.resolve().parent==expected
  for file in cache.iterdir():
   assert file.is_file() and file.suffix=='.docx';file.unlink()
  cache.rmdir()
  (OUT/'office-callback-contract.json').write_text(json.dumps({'checks':checks,'scope':'Local signed machine contract; actual browser editing is separately verified.'},indent=2),'utf8')

if __name__=='__main__':main()
