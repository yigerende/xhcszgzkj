"""Identity collision and historical image access on isolated native document fixtures."""
import base64,json,uuid
from smoke import ROOT,login,call
OUT=ROOT/'docs/verification/cloud-documents'

def main():
 a=login('admin');e=login('employee');checks=[];id=None
 def req(s,method,path,body=None,status=200):
  r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code);return r.json()
 def check(name,ok):assert ok,name;checks.append(name);print('PASS',name,flush=True)
 everyone=[{'type':'ALL','id':'*','minLevel':0,'maxLevel':100,'descendants':False}];owner=[{'type':'USER','id':'admin','minLevel':0,'maxLevel':100,'descendants':False}]
 try:
  category=req(a,'GET','/documents/categories')['items'][0]['id'];d=req(a,'POST','/documents/native',{'categoryId':category,'title':'Native boundary verification','requestId':str(uuid.uuid4())});id=d['id'];path='/documents/'+id
  d=req(a,'PUT',path+'/scope',{'version':d['version'],'audience':everyone,'editors':everyone,'downloaders':owner})
  req(a,'PUT',path+'/presence',{'clientId':'identity-collision'});req(e,'PUT',path+'/presence',{'clientId':'identity-collision'},400);check('Client identity cannot be claimed by another employee',True)
  st=req(a,'GET',path+'/native');body={'epoch':st['epoch'],'stepVersion':st['stepVersion'],'clientId':'identity-collision','requestId':str(uuid.uuid4()),'steps':[{'stepType':'replace','from':1,'to':1,'slice':{'content':[{'type':'text','text':'Identity-bound'}]}}]}
  req(e,'POST',path+'/native/steps',body,400);req(a,'POST',path+'/native/steps',body);check('Steps bind to the authenticated client owner',True)
  png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jfmcAAAAASUVORK5CYII=')
  r=call(a,'POST','/api'+path+'/assets',files={'file':('image.png',png,'image/png')});assert r.status_code==200;url=r.json()['url']
  st=req(a,'GET',path+'/native');body.update(epoch=st['epoch'],stepVersion=st['stepVersion'],requestId=str(uuid.uuid4()),steps=[{'stepType':'replace','from':0,'to':len('Identity-bound')+2,'slice':{'content':[{'type':'paragraph'},{'type':'image','attrs':{'src':url,'alt':'Historical image'}}]}}]);req(a,'POST',path+'/native/steps',body)
  d=req(a,'GET',path);d=req(a,'POST',path+'/publish',{'version':d['version']});old_revision=d['revision']
  st=req(a,'GET',path+'/native');body.update(stepVersion=st['stepVersion'],requestId=str(uuid.uuid4()),steps=[{'stepType':'replace','from':0,'to':3,'slice':{'content':[{'type':'paragraph','content':[{'type':'text','text':'Current without image'}]}]}}]);req(a,'POST',path+'/native/steps',body)
  d=req(a,'GET',path);d=req(a,'POST',path+'/publish',{'version':d['version']});d=req(a,'PUT',path+'/scope',{'version':d['version'],'audience':everyone,'editors':owner,'downloaders':owner})
  check('Published historical content remains readable',req(e,'GET',path+'/native?revision='+str(old_revision))['revision']==old_revision)
  check('Image of an authorized published historical version remains readable',call(e,'GET',url).status_code==200)
  r=call(a,'POST','/api'+path+'/assets',files={'file':('private.png',png,'image/png')});assert r.status_code==200
  check('Unpublished asset remains hidden from readers',call(e,'GET',r.json()['url']).status_code==404)
  d=req(a,'GET',path);req(a,'PUT',path+'/scope',{'version':d['version'],'audience':owner,'editors':owner,'downloaders':owner})
  check('Revocation applies to historical images',call(e,'GET',url).status_code==404)
 finally:
  if id:
   d=req(a,'GET','/documents/'+id);req(a,'POST','/documents/'+id+'/state',{'version':d['version'],'action':'archive'})
  (OUT/'native-boundaries.json').write_text(json.dumps({'checks':checks},indent=2),'utf8')

if __name__=='__main__':main()
