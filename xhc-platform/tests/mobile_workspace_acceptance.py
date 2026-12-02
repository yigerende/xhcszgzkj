"""Verify the mobile summary contract and preserve configured data/permission scopes."""
import json,uuid
from copy import deepcopy
from smoke import ROOT,login,call,check,checks
OUT=ROOT/'docs/verification/mobile-workspace-20261118'
OUT.mkdir(parents=True,exist_ok=True)
def main():
 s=login('admin');temporary=None
 def req(method,path,body=None,status=200):
  r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text[:250]);return r.json() if r.content else {}
 try:
  for slug in ['crm','research','supply','finance','hr']:
   a=req('GET','/mobile-applications/'+slug);p=req('GET','/admin/portals/'+a['portalId'])
   c=p['configuration'];before=json.loads((ROOT/'.local/mobile-workspace-redesign'/f'{slug}-portal-backup.json').read_text('utf8'))['configuration']
   check(slug+' uses published single-page summary layout',c['mobileLayout']=='workspace' and len(c['pages'])==1 and p['publishedVersion']==json.loads((ROOT/'.local/mobile-workspace-redesign/published.json').read_text('utf8'))[slug]['publishedVersion'])
   check(slug+' retains portal audience and allocation',all(c[k]==before[k] for k in ['audience','autoAssign','isDefault','navigation']))
   old={w['id']:w for w in before['widgets']}
   check(slug+' retains every business source, view and component permission',all(all(w.get(k)==old[w['id']].get(k) for k in ['sourceId','recordView','recordDisplay','recordScope','audience','mode','query']) for w in c['widgets']))
   quick=next(w for w in c['widgets'] if w['id']=='daily_shortcuts')
   check(slug+' shortcuts stay inside the authorized module',len(quick['menuIds'])==8 and set(quick['menuIds'])<={m['id'] for m in a['menus']})
   task=next(w for w in c['widgets'] if w['type']=='work')
   inbox=req('GET','/flows/inbox?mode=tasks&categoryId='+task['sourceId'])
   check(slug+' full list retains backend default page size',inbox['pageSize']==10)
  original=json.loads((ROOT/'.local/mobile-workspace-redesign/crm-portal-backup.json').read_text('utf8'))
  c=deepcopy(original['configuration']);c.update(name='TEMP mobile layout '+uuid.uuid4().hex[:8],autoAssign=False,isDefault=False,mobileLayout='workspace')
  c['widgets']=[dict(id='test_list',type='work',title='测试摘要',span=12,pageId='main',appearance={'mobilePreviewLimit':3})]
  temporary=req('POST','/admin/portals',dict(c,categoryId=original['categoryId']))
  check('Summary layout saves through portal API',temporary['configuration']['mobileLayout']=='workspace')
  for limit in [0,11,1.5,'3']:
   invalid=deepcopy(c);invalid['widgets'][0]['appearance']['mobilePreviewLimit']=limit
   req('PUT','/admin/portals/'+temporary['id'],dict(version=temporary['version'],configuration=invalid),400)
  check('Invalid summary sizes rejected without changing saved draft',req('GET','/admin/portals/'+temporary['id'])['version']==temporary['version'])
  invalid=deepcopy(c);invalid['widgets'][0]['type']='apps'
  req('PUT','/admin/portals/'+temporary['id'],dict(version=temporary['version'],configuration=invalid),400)
  check('List-only summary option rejected on shortcuts',True)
  menu=next(w for w in original['configuration']['widgets'] if w['type']=='apps')['menuIds'][0]
  valid=deepcopy(c);valid['widgets'][0].update(type='apps',menuIds=[menu],appearance={'mobileMenuLabels':{menu:'手机短名称'}})
  temporary=req('PUT','/admin/portals/'+temporary['id'],dict(version=temporary['version'],configuration=valid))
  check('Mobile short labels persist independently from menu names',temporary['configuration']['widgets'][0]['appearance']['mobileMenuLabels'][menu]=='手机短名称')
  for labels in [{'unselected-menu':'无效'}, {menu:'超长名称'*5}]:
   invalid=deepcopy(valid);invalid['widgets'][0]['appearance']['mobileMenuLabels']=labels
   req('PUT','/admin/portals/'+temporary['id'],dict(version=temporary['version'],configuration=invalid),400)
  check('Unselected or overlong mobile labels rejected',True)
  for layout in ['standard','workbench','company','workspace']:
   c['mobileLayout']=layout
   temporary=req('PUT','/admin/portals/'+temporary['id'],dict(version=temporary['version'],configuration=c))
  check('All existing mobile layouts remain compatible',True)
 finally:
  if temporary:
   req('DELETE','/admin/portals/'+temporary['id']+'?version='+str(temporary['version']))
   check('Exact temporary portal recycled without business records',True)
  OUT.joinpath('api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
