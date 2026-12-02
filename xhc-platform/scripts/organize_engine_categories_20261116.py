"""Explicit one-time audited category consolidation; never runs at startup."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from smoke import login,call,ROOT

def main():
    receipt=ROOT/'.local/engine-workbench-20261116/native-categories-receipt.json'
    if receipt.exists():raise SystemExit('Already applied; inspect receipt instead of rerunning')
    a=login('admin');events=[]
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:200]);return r.json()
    def log(v):
        events.append(v);receipt.with_suffix('.progress.json').write_text(json.dumps(events,ensure_ascii=False,indent=2),'utf8')
    for kind in ['flows','models']:
        cats=req('GET',f'/admin/engine-categories/{kind}?pageSize=1000')['items']
        sources=[c for c in cats if c['name'].startswith('OA · ')]
        roots=[c for c in cats if c['name'].startswith('旧 OA 在用流程')]
        native={c['name']:c for c in cats if c not in sources and c not in roots}
        configs=req('GET','/admin/'+('flow-designs' if kind=='flows' else 'models'))
        def target(name):
            if name in native:return native[name]
            parent=target('总结与计划')['id'] if name=='月报' else None
            row=req('POST',f'/admin/engine-categories/{kind}',dict(name=name,description='公司业务配置分类',sortOrder=30,version=0,parentId=parent));native[name]=row;log(dict(kind=kind,created=row['id'],name=name));return row
        for c in sources:
            name=c['name'].removeprefix('OA · ');name={'科研管理':'研发管理','营销管理':'营销协同'}.get(name,name)
            dst=target(name)
            for item in [x for x in configs if x['category_id']==c['id']]:
                result=req('PUT',f'/admin/engine-categories/{kind}/assign/'+item['id'],dict(categoryId=dst['id'],version=item['version']))
                log(dict(kind=kind,id=item['id'],before=c['id'],after=dst['id'],version=result['version']))
            req('DELETE',f'/admin/engine-categories/{kind}/{c["id"]}?version={c["version"]}');log(dict(kind=kind,removedEmpty=c['id']))
        for c in roots:
            req('DELETE',f'/admin/engine-categories/{kind}/{c["id"]}?version={c["version"]}');log(dict(kind=kind,removedEmpty=c['id']))
    receipt.write_text(json.dumps(dict(events=events),ensure_ascii=False,indent=2),'utf8')
    print('Native categories applied; moved configurations:',sum('before' in e for e in events))

if __name__=='__main__':main()
