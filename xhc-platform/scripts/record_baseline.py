import json,subprocess,sys
from pathlib import Path
from dev import ROOT,tools,env
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
docs=ROOT/'docs'
admin=login('admin')
spec=call(admin,'GET','/api/openapi')
spec.raise_for_status()
(ROOT/'contracts').mkdir(exist_ok=True)
(ROOT/'contracts/openapi.json').write_text(json.dumps(spec.json(),ensure_ascii=False,indent=2),encoding='utf-8')
packages=json.loads((ROOT/'package.json').read_text())
status=call(admin,'GET','/api/admin/overview').json()
baseline={'date':'2026-10-20','frontend':packages['dependencies'],'frontendBuild':packages['devDependencies'],
 'java':'21.0.12.1','node':'24.22.0','maven':'3.9.11','springBoot':'4.1.1','flowable':'8.0.0','mybatisStarter':'4.0.1',
 'database':status['database'],'apiContract':'contracts/openapi.json','runtime':'local Windows, loopback only','agent':'not configured',
 'redis':{'localRuntime':'Memurai 4.1.2','compatibleApi':'7.2.5','port':16379,'uses':['Spring Session','login rate limits'],'namespace':'xhc:dev'}}
(docs/'dependency-lock.json').write_text(json.dumps(baseline,ensure_ascii=False,indent=2),encoding='utf-8')
subprocess.run([str(Path(tools()['maven'])/'bin/mvn.cmd'),'-B','-ntp','dependency:tree','-DoutputFile='+str(docs/'maven-dependency-tree.txt')],cwd=ROOT/'server',env=env(),check=True)
print('API contract and dependency baseline recorded.',flush=True)
