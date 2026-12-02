"""Additive names for configured view menus; retain user-changed names."""
import json
import configure_research as b
b.a=b.login('admin');r=json.loads((b.ROOT/'.local/application-marketing-collaboration-receipt.json').read_text('utf-8'));m=json.loads((b.ROOT/'configurations/marketing-collaboration/manifest.json').read_text('utf-8'));menus=b.request('GET','/admin/menus')
for model in m['models']:
 key=model['id']+':mine'
 if key not in r['menus']:continue
 old=next(x for x in menus if x['id']==r['menus'][key])
 if old['name']!='我负责的':continue
 b.request('PUT','/admin/menus/'+old['id'],{k:old[k] for k in ['version','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description']}|{'name':model['name']+' · 我负责的'})
print('Distinct marketing navigation labels applied without replacing custom labels.')
