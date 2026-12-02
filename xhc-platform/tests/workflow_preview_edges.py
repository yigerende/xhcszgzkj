"""Local preview permission and existing-record regression, no real business data."""
import json,uuid
from category_fixtures import category_id
from smoke import ROOT,login,call,check,checks
from audit import sql

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 a=login('admin');e=login('employee');f=json.loads((ROOT/'.local/v23-ui-fixture.json').read_text(encoding='utf-8'))
 def req(method,path,body=None,session=a):
  r=call(session,method,path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:250]);return r.json()
 d=req('GET','/api/admin/flow-designs/'+f['flow'])['definition']
 d['application']=dict(id='napplication',name='申请',condition=None,approver=dict(type='APPLICANT',id='',includeDescendants=False),fields={'title':'EDIT','amount':'READ','secret':'HIDDEN','files':'EDIT'},before=['VALIDATE_FORM'],after=['RECORD_CHECKPOINT'])
 fid='preview_'+uuid.uuid4().hex[:8];flow=req('POST','/api/admin/flow-designs',dict(categoryId=category_id('flows'),id=fid,name='预览边界验收 '+fid,definition=d));req('POST','/api/admin/flow-designs/'+fid+'/publish',dict(version=flow['version']))
 grant=req('GET','/api/admin/access/resources/flow:'+fid+':start');req('PUT','/api/admin/access/resources/flow:'+fid+':start',{**grant['resource'],'rules':grant['rules']+[dict(subjectType='USER',subjectId='employee',minLevel=0,maxLevel=100,includeDescendants=False)]})
 record=req('POST','/api/models/'+f['model']+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data={'title':'Preview only '+fid,'amount':200,'secret':'PRIVATE-'+fid,'files':[]}),e)
 base=dict(version=1,revision=0,recordId=record['id'],data={});path='/api/flows/'+fid+'/route-preview'
 before=sql('SELECT count(*) FROM workflow_run');g=req('POST',path,base,e)
 check('Preview preserves saved readonly routing values when omitted',g['steps'][1]['branches'][0]['state']=='EXPECTED')
 check('Skipped approval still previews resolvable staff',g['steps'][1]['branches'][1]['steps'][0]['people'][0]['id']=='admin')
 check('Preview leaves workflow instance count unchanged',before==sql('SELECT count(*) FROM workflow_run'))
 check('Readonly routing field cannot be forged',call(e,'POST',path,json={**base,'data':{'amount':1}}).status_code==400)
 check('Hidden application field cannot be supplied',call(e,'POST',path,json={**base,'data':{'secret':'spoof'}}).status_code==400)
 check('Foreign saved record preview denied',call(a,'POST',path,json=base).status_code==404)
 check('Preview serializes no hidden field value','PRIVATE-'+fid not in json.dumps(g))
 g=req('POST',path,dict(version=1,revision=0,data={}),e);check('New missing-value preview remains unresolved',g['steps'][1]['branches'][0]['state']=='UNRESOLVED')
 (ROOT/'docs/verification/workflow-center/preview-edges.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
 (ROOT/'.local/v23-preview-fixture.json').write_text(json.dumps(dict(model=f['model'],flow=fid,record=record['id'])),encoding='utf-8')

if __name__=='__main__':main()
