"""Mount the existing announcement editor for authorized HR employees."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
PATH=ROOT/'.local/hr-notice-entry-20261116.json'
PARENT='menu:custom:2458f4ca862b40d0848628c58534b956'
def main():
    if '--apply' not in sys.argv:print('Use --apply to configure HR announcement management');return
    a=login('admin');receipt=json.loads(PATH.read_text('utf8')) if PATH.exists() else {}
    if receipt.get('complete'):print('Already configured; preserve subsequent edits');return
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
    def persist():PATH.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
    roles=[dict(subjectType='ROLE',subjectId=code,includeDescendants=False,minLevel=0,maxLevel=100) for code in ['ADMIN','HR_OPERATOR','HR_REVIEW']]
    if not receipt:
        assert not any(m.get('pageKey')=='management:notices' for m in req('GET','/admin/menus')),'Review existing mount before moving it'
        receipt['functionBefore']=req('GET','/admin/access/resources/notices:manage');persist()
    if not receipt.get('menu'):
        receipt['menu']=req('POST','/admin/menus',dict(name='公告管理',kind='SIDE_MENU',parentId=PARENT,pageKey='management:notices',icon='bell',sortOrder=15,enabled=True,minLevel=0,description='人事与行政维护公告分类、内容、发布范围和阅读确认'));persist()
    if not receipt.get('menuAccess'):
        v=req('GET','/admin/access/resources/'+receipt['menu']['id']);req('PUT','/admin/access/resources/'+receipt['menu']['id'],{**v['resource'],'rules':roles});receipt['menuAccess']=True;persist()
    if not receipt.get('functionAccess'):
        v=req('GET','/admin/access/resources/notices:manage');assert v==receipt['functionBefore'],'Notice permissions changed independently'
        rules=v['rules']+[r for r in roles if r not in v['rules']]
        req('PUT','/admin/access/resources/notices:manage',{**v['resource'],'rules':rules});receipt['functionAccess']=True;persist()
    receipt['complete']=True;persist();print('HR announcement management mounted with HR_OPERATOR and HR_REVIEW permissions')
if __name__=='__main__':main()
