"""Explicit category setup for retained development fixtures; production creation has no fallback."""
from smoke import login,call
_cache={}
def category_id(kind):
 if kind not in _cache:
  session=login('admin');name='自动验收模型' if kind=='models' else '自动验收流程'
  response=call(session,'GET','/api/admin/engine-categories/'+kind,params={'q':name,'pageSize':10});response.raise_for_status()
  existing=next((r for r in response.json()['items'] if r['name']==name),None)
  if existing is None:
   response=call(session,'POST','/api/admin/engine-categories/'+kind,json={'name':name,'description':'自动验收保留配置，非真实业务','sortOrder':9999,'version':0});response.raise_for_status();existing=response.json()
  _cache[kind]=existing['id'];session.close()
 return _cache[kind]
