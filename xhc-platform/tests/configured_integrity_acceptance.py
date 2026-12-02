"""Generic engine integrity regression against isolated PostgreSQL, with finally cleanup."""
import json,uuid
from concurrent.futures import ThreadPoolExecutor
from smoke import ROOT,login,call,check,checks
from fixture_cleanup import FixtureCleanup
OUT=ROOT/'docs/verification/people-finance';OUT.mkdir(parents=True,exist_ok=True)
a=None;fixture=FixtureCleanup();cat=None

def req(method,path,body=None,status=200):
 r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
 if r.status_code!=status:print(r.status_code,r.text[:300])
 check(method+' '+path+' '+str(status),r.status_code==status)
 return r.json() if r.content else {}
def field(k,t='text',**kw):return dict(key=k,label=k,type=t,required=k=='title',width=1,options=[],**kw)
def main():
 global a,cat
 a=login('admin');tag=uuid.uuid4().hex[:8];mid='integrity_'+tag
 cat=req('POST','/admin/engine-categories/models',dict(name='完整性验收 '+tag,description='本次验证后清理',sortOrder=9998))
 schema=dict(titleField='title',fields=[field('title'),field('period'),field('base','number'),field('divisor','number'),field('amount','money',calculation=dict(op='EXPRESSION',expression='ROUND(base / divisor, 2)',scale=2)),{**field('status','select'),'options':['草稿','已确认']}],constraints=[dict(type='UNIQUE',id='unique_period',fields=['period'],message='期间唯一'),dict(type='FORMAT',field='period',format='PERIOD',message='期间格式无效'),dict(type='IMMUTABLE_AFTER',field='status',values=['已确认'],**{'except':[]},message='已锁定')])
 m=req('POST','/admin/models',dict(id=mid,name='完整性验收 '+tag,description='finally 清理',categoryId=cat['id'],schema=schema));fixture.register('models',mid)
 m=req('POST','/admin/models/'+mid+'/publish',{'version':m['version']})
 base=dict(title='并发唯一性验证',period='2026-10',base=100,divisor=3,status='草稿')
 def insert(data):return call(a,'POST','/api/models/'+mid+'/records',json=dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data))
 with ThreadPoolExecutor(max_workers=2) as pool:rr=list(pool.map(insert,[base,base]))
 for r in rr:
  if r.status_code==200:fixture.register('records',r.json()['id'])
 check('Concurrent distinct commands cannot duplicate business key',sorted(r.status_code for r in rr)==[200,409])
 r=next(r.json() for r in rr if r.status_code==200)
 check('Exact server round 100/3',r['data']['amount']==33.33)
 check('Invalid month rejected',insert({**base,'period':'2026-13'}).status_code==400)
 check('Zero denominator rejected',insert({**base,'period':'2026-11','divisor':0}).status_code==400)
 locked=req('PUT','/models/'+mid+'/records/'+r['id'],dict(version=r['version'],data={**r['data'],'status':'已确认'}))
 check('Lock flags returned',locked['locked'] and not locked['can_edit'] and not locked['can_archive'])
 req('PUT','/models/'+mid+'/records/'+r['id'],dict(version=locked['version'],data={**locked['data'],'base':101}),409)
 req('POST','/models/'+mid+'/records/'+r['id']+'/archive',dict(version=locked['version']),409)
 # Immutable old release semantics make in-place key changes unsafe: publishing must reject them.
 changed={**schema,'constraints':schema['constraints'][1:]}
 m=req('PUT','/admin/models/'+mid,dict(version=m['version'],name=m['name'],description=m['description'],schema=changed))
 req('POST','/admin/models/'+mid+'/publish',{'version':m['version']},400)
 cyclic={**schema,'fields':[field('title'),field('first','number',calculation=dict(op='EXPRESSION',expression='second',scale=2)),field('second','number',calculation=dict(op='EXPRESSION',expression='first',scale=2))],'constraints':[]}
 req('PUT','/admin/models/'+mid,dict(version=m['version'],name=m['name'],description=m['description'],schema=cyclic),400)
 print('Integrity checks passed',len(checks))
if __name__=='__main__':
 try:main()
 finally:
  try:fixture.cleanup()
  finally:
   if cat:req('DELETE','/admin/engine-categories/models/'+cat['id']+'?version='+str(cat['version']))
   (OUT/('integrity-'+fixture.id+'.json')).write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
