import concurrent.futures,json,urllib.request,requests
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
dependencies=['vue','vue-router','pinia','element-plus','@element-plus/icons-vue','@form-create/element-ui','@form-create/designer']
dev=['typescript','vite','@vitejs/plugin-vue','vue-tsc','@types/node']
def resolve(name):
    url='https://registry.npmjs.org/'+name.replace('/','%2f')
    response=requests.get(url,timeout=30);response.raise_for_status();data=response.json()
    majors={'vue':3,'vue-router':4,'pinia':3,'typescript':5,'@types/node':24,'@form-create/element-ui':3,'@form-create/designer':3}
    if name in majors:
        candidates=[v for v in data['versions'] if v.startswith(str(majors[name])+'.') and all(s.isdigit() for s in v.split('.'))]
        version=max(candidates,key=lambda s:tuple(map(int,s.split('.'))))
    else:version=data['dist-tags']['latest']
    print(name,version,'peers=',data['versions'][version].get('peerDependencies'),flush=True)
    return name,version
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:versions=dict(ex.map(resolve,dependencies+dev))
package={'name':'xhc-platform','version':'0.1.0','private':True,'type':'module','engines':{'node':'>=24 <25'},'scripts':{
 'dev:portal':'vite --config apps/portal/vite.config.ts','dev:admin':'vite --config apps/admin/vite.config.ts',
 'typecheck':'vue-tsc --noEmit','build':'npm run typecheck && vite build --config apps/portal/vite.config.ts && vite build --config apps/admin/vite.config.ts'
},'dependencies':{k:versions[k] for k in dependencies},'devDependencies':{k:versions[k] for k in dev}}
(ROOT/'package.json').write_text(json.dumps(package,indent=2)+'\n',encoding='utf-8')
