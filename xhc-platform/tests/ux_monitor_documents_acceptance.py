"""New monitor diagnostics and document navigation must preserve scope and business state."""
import json,uuid
from smoke import ROOT,call
from engine_regression_support import EngineCase,field
OUT=ROOT/'docs/verification/system-ux-optimization-20261119/monitor-documents'

def main():
 with EngineCase(OUT) as t:
  who,u=t.employee();doc=None
  schema=dict(titleField='title',fields=[field('title'),field('amount','number')]);m=t.model('monitor',schema);mid=m['id'];t.menu(mid)
  def node(id):return dict(id=id,name=id,approver=dict(type='APPLICANT',id='',includeDescendants=False),condition=None,fields={'title':'EDIT','amount':'EDIT'},before=[],after=[])
  d=dict(modelId=mid,modelVersion=1,application=node('napplication'),archive=node('narchive'),nodes=[node('nreview')],connections=[dict(id='e_start',name='进入审核',**{'from':'napplication','to':'nreview'},condition=None),dict(id='e_end',name='满足条件归档',**{'from':'nreview','to':'narchive'},condition=dict(field='amount',op='GT',value=0))],beforeSubmit=['VALIDATE_FORM'],afterComplete=['WRITE_STATUS'])
  f=t.flow('monitor',d);r=t.record(mid,{'title':'TEMP monitor evidence','amount':0})
  run=t.req('POST','/flows/runs',dict(workflowId=f['id'],workflowVersion=1,recordId=r['id'],recordVersion=r['version'],requestId=str(uuid.uuid4())));t.fx.register('runs',run['id'])
  path='/flows/runs/'+run['id'];run=t.req('GET',path)
  decision=dict(version=run['version'],recordVersion=run['recordVersion'],taskId=run['taskId'],decision='APPROVE',patch={},comment='TEMP diagnosis')
  t.req('POST',path+'/decision',decision,status=400)
  base='/admin/flow-operations/monitor?workflowId='+f['id']
  flagged=t.req('GET',base+'&issue=ROUTING');t.check('Rolled-back exit failure appears in monitored scope',flagged['total']==1 and flagged['items'][0]['recent_failure']=='ROUTING')
  t.check('Failure diagnosis does not advance or mutate run',t.req('GET',path)['version']==run['version'])
  denied=call(u,'GET','/api'+base+'&issue=ROUTING');t.check('Employee without monitoring rights cannot inspect failures',denied.status_code==403)
  t.req('POST',path+'/decision',{**decision,'patch':{'amount':1}});t.check('Successful retry clears active failure queue',t.req('GET',base+'&issue=FAILED')['total']==0)
  try:
   for g in ['documents:read','documents:write']:t.grant(g,who)
   cat=t.req('GET','/documents/categories')['items'][0]['id'];doc=t.req('POST','/documents/native',dict(categoryId=cat,title='TEMP UX document '+t.tag,requestId=str(uuid.uuid4())))
   dp='/documents/'+doc['id'];rule=lambda person:dict(type='USER',id=person,minLevel=0,maxLevel=100,descendants=False)
   doc=t.req('PUT',dp+'/scope',dict(version=doc['version'],audience=[rule('admin'),rule(who)],editors=[rule('admin'),rule(who)],downloaders=[rule('admin')]))
   t.req('POST',dp+'/visit',session=u);recent=t.req('GET','/documents?view=recent',session=u);t.check('Recent documents contain the authorized visited record',recent['total']==1 and recent['items'][0]['id']==doc['id'])
   t.req('POST',dp+'/visit',session=u);t.check('Repeated visits do not duplicate records',t.req('GET','/documents?view=recent',session=u)['total']==1)
   doc=t.req('PUT',dp+'/scope',dict(version=doc['version'],audience=[rule('admin')],editors=[rule('admin')],downloaders=[rule('admin')]))
   t.check('Revoking scope removes recent title and count immediately',t.req('GET','/documents?view=recent',session=u)['total']==0)
   t.req('POST',dp+'/visit',session=u,status=404)
   review=t.req('GET','/documents/asset-review?pageSize=1000');t.check('Review shows source, publication and reference metadata',any(x['id']==doc['id'] and x['reference_count']==0 and x['published_revision'] is None for x in review['items']))
   t.req('GET','/documents/asset-review',session=u,status=403)
  finally:
   if doc:
    doc=t.req('GET','/documents/'+doc['id']);t.req('POST','/documents/'+doc['id']+'/state',dict(version=doc['version'],action='archive'));(OUT/'document-cleanup.json').write_text(json.dumps(dict(id=doc['id'],archived=True)),'utf8')
if __name__=='__main__':main()
