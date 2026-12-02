"""Apply the user-approved three-level CRM layout through audited local admin APIs.
Run once for a new local installation. Existing page IDs, paths, bindings and grants are preserved.
"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import ROOT,login,call
GROUPS=[
 ('客户资源','users','客户、联系人、线索与公海统一管理。',['customers','contacts','leads','pool']),
 ('销售协作','briefcase','跟进销售机会，协同产品及样品工作。',['opportunities','activities','products','samples']),
 ('交易管理','file','从报价与合同到订单、回款和开票。',['quotes','contracts','orders','receivables','payments','invoices']),
 ('服务营销','sparkles','客户服务与市场营销协同。',['service','campaigns']),
 ('渠道管理','building','渠道伙伴与渠道商机管理。',['partners','registrations'])]
def main():
 a=login('admin');receipt=ROOT/'.local/crm-navigation-layout.json'
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
  if r.status_code!=200:raise RuntimeError(str(r.status_code)+' '+path+' '+r.text[:300])
  return r.json()
 def menus():return req('GET','/admin/menus')
 current=menus();before={m['id']:m for m in current};root='menu:crm'
 if receipt.exists():
  groups=json.loads(receipt.read_text(encoding='utf8'))['groups']
 else:
  groups={};receipt.write_text(json.dumps(dict(groups=groups,before=current),ensure_ascii=False,indent=2),encoding='utf8')
 for i,(name,icon,description,keys) in enumerate(GROUPS):
  id=groups.get(name)
  if id is None:
   id=req('POST','/admin/menus',dict(name=name,kind='SIDE_MENU',parentId=root,pageKey='workspace',icon=icon,sortOrder=20+i*10,enabled=True,minLevel=0,description=description))['id'];groups[name]=id
   saved=json.loads(receipt.read_text(encoding='utf8'));saved['groups']=groups;receipt.write_text(json.dumps(saved,ensure_ascii=False,indent=2),encoding='utf8')
   resource=req('GET','/admin/access/resources/'+id)
   # Transparent grouping: root and leaf grants continue to constrain every business page.
   req('PUT','/admin/access/resources/'+id,{**resource['resource'],'rules':[dict(subjectType='ALL',subjectId='*',includeDescendants=False,minLevel=0,maxLevel=100)]})
  for key in keys:
   snapshot=menus();leaf=next(m for m in snapshot if m['pageKey']=='crm-'+key)
   if leaf['parentId']==id:continue
   if leaf['parentId']!=root:raise RuntimeError('CRM page already customized: '+key)
   req('POST','/admin/menus/move',dict(id=leaf['id'],parentId=id,beforeId=None,versions=[dict(id=m['id'],version=m['version']) for m in snapshot]))
  print('Configured',name,flush=True)
 order=['menu:crm:overview',*groups.values(),'menu:crm:analytics']
 for i,id in enumerate(order):
  row=next(m for m in menus() if m['id']==id)
  req('PUT','/admin/menus/'+id,{**row,'sortOrder':(i+1)*10})
 final={m['id']:m for m in menus()}
 for id,row in before.items():
  if id.startswith('menu:crm:'):assert all(row[k]==final[id][k] for k in ['id','path','pageKey','enabled','minLevel'])
 print('CRM now has 5 groups, 2 direct pages, and all 20 business pages preserved.')
if __name__=='__main__':main()
