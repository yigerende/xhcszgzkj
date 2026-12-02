"""Large offline catch-up is bounded; current content and normal incremental sync remain available."""
import json,uuid
from smoke import ROOT,login,call

def main():
 a=login('admin');id=None;checks=[]
 def req(method,path,body=None,status=200):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code);return r.json()
 def check(name,ok=True):assert ok,name;checks.append(name);print('PASS',name,flush=True)
 try:
  category=req('GET','/documents/categories')['items'][0]['id'];d=req('POST','/documents/native',{'categoryId':category,'title':'Bounded native catchup','requestId':str(uuid.uuid4())});id=d['id'];path='/documents/'+id
  req('PUT',path+'/presence',{'clientId':'catchup-bound'});state=req('GET',path+'/native');size=2
  for n in range(6):
   value=str(n)+('a'*349999)
   body={'epoch':state['epoch'],'stepVersion':n,'clientId':'catchup-bound','requestId':str(uuid.uuid4()),'steps':[{'stepType':'replace','from':0,'to':size,'slice':{'content':[{'type':'paragraph','content':[{'type':'text','text':value}]}]}}]}
   saved=req('POST',path+'/native/steps',body);size=len(value)+2;assert saved['stepVersion']==n+1
  check('Six real large revisions saved')
  req('GET',path+'/native/steps?epoch='+state['epoch']+'&since=0',status=409);check('More than 2 MB offline steps rejected with recoverable conflict')
  latest=req('GET',path+'/native');check('Current snapshot remains available',latest['stepVersion']==6 and latest['content']['content'][0]['content'][0]['text'].startswith('5'))
  tail=req('GET',path+'/native/steps?epoch='+state['epoch']+'&since=5');check('Bounded recent change remains synchronizable',len(tail['steps'])==1 and tail['stepVersion']==6)
 finally:
  if id:
   d=req('GET','/documents/'+id);req('POST','/documents/'+id+'/state',{'version':d['version'],'action':'archive'})
  (ROOT/'docs/verification/cloud-documents/native-catchup.json').write_text(json.dumps({'checks':checks},indent=2),'utf8')

if __name__=='__main__':main()
