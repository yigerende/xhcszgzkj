"""One sales CRM entry. Menu-only audited changes; preserves all business grants."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/crm-menu-consolidation-20261116'
CRM='menu:crm';OLD='menu:custom:8be502364f534b21ad2baf418bd95e6a'
DEMAND='menu:custom:3c6a5c4a1d8647fea128af1ac4008224'
SAMPLES='menu:custom:0b0068899eee429087c18378a4a138c1'
GOALS='menu:custom:ca128debdd3f4ae2915a5a827c278f7c'
GLOBAL='menu:custom:6086807c23fb4596ad10c4e77d9a8d41'
MINE='menu:custom:665691f3712e4cfca8dd2fcf9cf2dbf2'
SALES='menu:custom:60dd40a7f0814ae3bccc5fe166acd6bb'
TRADE='menu:custom:6742fc04850b43c4ad88f4fd08880c9a'
SERVICE='menu:custom:9aaaa4b0c9394de5b0bc31ad0e1ff050'
ALL=dict(subjectType='ALL',subjectId='*',includeDescendants=False,minLevel=0,maxLevel=100)

def main():
    if '--apply' not in sys.argv:print('Use --apply for the reviewed menu consolidation');return
    a=login('admin');path=LOCAL/'receipt.json';baseline=json.loads((LOCAL/'access-before.json').read_text('utf8'))
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
    menus=lambda:{m['id']:m for m in req('GET','/admin/menus')}
    receipt=json.loads(path.read_text('utf8')) if path.exists() else dict(done=[],expected={x['id']:x for x in json.loads((LOCAL/'resources-before.json').read_text('utf8')) if x['kind']!='FUNCTION'})
    if receipt.get('complete'):print('Already consolidated; preserve current administrator edits');return
    def persist():path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
    def perform(key,fn):
        if key in receipt['done']:return
        assert menus()==receipt['expected'],'Menu configuration changed outside this installer; review before continuing'
        fn();receipt['expected']=menus();receipt['done'].append(key);persist();print(key,flush=True)
    def move(id,parent,before=None):
        perform('move:'+id,lambda:req('POST','/admin/menus/move',dict(id=id,parentId=parent,beforeId=before,versions=[dict(id=x['id'],version=x['version']) for x in receipt['expected'].values()])))
    def update(id,**changes):perform('edit:'+id,lambda:req('PUT','/admin/menus/'+id,{**receipt['expected'][id],**changes}))
    def transparent(id):
        def apply():
            live=req('GET','/admin/access/resources/'+id)
            assert live['rules']==baseline[id]['rules'],'Permissions changed independently'
            req('PUT','/admin/access/resources/'+id,{**live['resource'],'rules':[ALL]})
        perform('directory-access:'+id,apply)
    def roles(id):
        rules=baseline[id]['rules']
        assert all(r['subjectType']=='ROLE' and r['minLevel']==0 and r['maxLevel']==100 for r in rules)
        assert baseline[id]['resource']['minLevel']==0
        return {r['subjectId'] for r in rules}
    old_roles=roles(OLD)
    # Removing a parent gate is safe only when each retained child is already stricter.
    for parent in [DEMAND,SAMPLES,GOALS,GLOBAL]:
        assert roles(parent)<=old_roles
        for id,v in baseline.items():
            if v['resource']['kind']!='FUNCTION' and v['resource']['parentId']==parent:assert roles(id)<=roles(parent)
    assert roles(MINE)<=roles(GOALS)
    transparent(DEMAND);transparent(GOALS)
    move(DEMAND,CRM,TRADE)
    for id,v in baseline.items():
        if v['resource']['kind']!='FUNCTION' and v['resource']['parentId']==SAMPLES:move(id,DEMAND)
    move('menu:crm:samples',DEMAND)
    move(GOALS,CRM,SERVICE)
    first=next(x['id'] for x in sorted(receipt['expected'].values(),key=lambda x:x['sortOrder']) if x['parentId']==GOALS)
    move(MINE,GOALS,first);move('menu:crm:analytics',GOALS)
    move(GLOBAL,CRM)
    update(DEMAND,name='需求与送样',description='客户需求、研发衔接、制样检验、寄送及客户验证')
    update(GOALS,name='业绩与目标',description='我的业绩、责任库存、绩效、销售目标及授权销售分析')
    update(GLOBAL,name='销售协同管理',description='销售主管与授权管理人员的全局协同台账')
    update(SALES,name='商机与跟进')
    update('menu:crm:samples',name='CRM 样品登记')
    update(SAMPLES,enabled=False,description='已合并到客户管理的需求与送样分类，保留原菜单标识')
    update(OLD,enabled=False,description='销售入口已统一到客户管理，原业务和权限均保留')
    # Validate all existing leaf/menu business grants, not just the current administrator.
    for id,v in baseline.items():
        if id in [DEMAND,GOALS]:continue
        current=req('GET','/admin/access/resources/'+id)
        assert current['rules']==v['rules'],'Unexpected grant mutation: '+id
    receipt['complete']=True;persist();print('CRM consolidation complete; business grants retained')

if __name__=='__main__':main()
