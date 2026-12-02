"""Browser field mapping validates source/target access, pinned versions and snapshot semantics."""
import json,uuid
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql,literal
def main():
 a=login('admin');e=login('employee');tag=uuid.uuid4().hex[:8];source='source_'+tag;target='target_'+tag;bid='browser_'+tag
 def req(method,path,body=None,session=a,status=200):
  r=call(session,method,path,**({'json':body} if body is not None else {}))
  if r.status_code!=status:print(r.status_code,r.text[:400],flush=True)
  check(method+' '+path+' '+str(status),r.status_code==status);return r.json()
 def grant(id,enabled=True):
  p='/api/admin/access/resources/'+id;x=req('GET',p);rules=[{'subjectType':'ROLE','subjectId':'ADMIN','minLevel':0,'maxLevel':100,'includeDescendants':False}]
  if enabled:rules.append({'subjectType':'USER','subjectId':'employee','minLevel':0,'maxLevel':100,'includeDescendants':False})
  req('PUT',p,{**x['resource'],'rules':rules})
 field=lambda key,t='text',**kw:dict(key=key,label=key,type=t,width=1,required=key=='title',options=[],**kw)
 def model(id,schema):
  req('POST','/api/admin/models',{'categoryId':category_id('models'),'id':id,'name':'带出验收 '+id,'description':'隔离验收','schema':schema});req('POST','/api/admin/models/'+id+'/publish',{'version':1})
  for op in ['read','create','edit','delete']:grant('model:'+id+':'+op)
 def create(id,data,session=e,status=200):return req('POST','/api/models/'+id+'/records',{'schemaVersion':1,'requestId':str(uuid.uuid4()),'data':data},session,status)
 model(source,{'titleField':'title','fields':[field('title'),field('price','money'),field('code')]})
 record=create(source,{'title':'选择此物料','price':12.5,'code':'SRC-'+tag});foreign=create(source,{'title':'其他人','price':99,'code':'FOREIGN'},a)
 d={'modelId':source,'modelVersion':1,'labelField':'title','columns':['title','price','code'],'searchFields':['title'],'conditions':[],'pageSize':10}
 req('POST','/api/admin/browsers',{'id':bid,'name':'带出浏览框 '+tag,'version':0,'enabled':True,'definition':d});grant('browser:'+bid+':use')
 ref=field('ref','browser',config={'browserId':bid,'version':1,'multiple':False,'fillMappings':[{'source':'price','target':'price'},{'source':'code','target':'code'}]})
 schema={'titleField':'title','fields':[field('title'),ref,field('price','money'),field('code'),field('items','subtable',config={'fields':[ref,field('price','money'),field('code')]})]}
 model(target,schema)
 selection=[{'id':record['id'],'label':'选择此物料'}]
 rec=create(target,{'title':'带出测试','ref':selection,'price':999,'code':'forged','items':[{'ref':selection,'price':888}]});check('server mapping overwrites forged value',rec['data']['price']==12.5 and rec['data']['code']=='SRC-'+tag);check('subtable maps same-row fields',rec['data']['items'][0]['price']==12.5)
 create(target,{'title':'越权选择','ref':[{'id':foreign['id'],'label':'其他人'}]},status=400)
 grant('browser:'+bid+':use',False);create(target,{'title':'撤权选择','ref':selection},status=403)
 kept=req('PUT','/api/models/'+target+'/records/'+rec['id'],{'version':rec['version'],'data':{**rec['data'],'title':'未改引用保留快照'}},e);check('unchanged reference retains stored values after revocation',kept['data']['price']==12.5);grant('browser:'+bid+':use')
 cleared=req('PUT','/api/models/'+target+'/records/'+rec['id'],{'version':kept['version'],'data':{**kept['data'],'ref':[]}},e);check('clear reference clears mapped main fields',cleared['data']['price'] is None and cleared['data']['code'] is None)
 printdata=req('GET','/api/models/'+target+'/records/'+rec['id']+'/print',session=e);check('printing uses current authorized record',printdata['id']==rec['id']);req('GET','/api/models/'+target+'/records/'+rec['id']+'/print',status=404)
 # Changed references must never write protected targets after normalization.
 policy=req('POST','/api/admin/model-security/'+target+'/fields',{'field':'price'});grant(policy['write_resource'],False)
 create(target,{'title':'保护字段不能带出','ref':selection},status=403)
 grant(policy['write_resource'])
 policy_source=req('POST','/api/admin/model-security/'+source+'/fields',{'field':'code'});grant(policy_source['read_resource'],False)
 create(target,{'title':'隐藏来源不能带出','ref':selection},status=403)
 grant(policy_source['read_resource'])
 (ROOT/'.local/engine-mapping-fixture.json').write_text(json.dumps({'source':source,'target':target,'browser':bid,'sourceRecord':record['id'],'tag':tag}),encoding='utf-8')
 check('printing has server audit',int(sql("SELECT count(*) FROM audit_event WHERE action='form:print-prepare' AND stage='RESULT' AND resource_id="+literal(rec['id'])))>=2)
 (ROOT/'docs/verification/engine-enhancement/mappings.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
