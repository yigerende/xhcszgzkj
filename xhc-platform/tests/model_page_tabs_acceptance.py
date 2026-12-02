"""Isolated configuration, permission and browser checks for generic model page tabs."""
import json,uuid,sys
from copy import deepcopy as cp
from smoke import login,call,ROOT
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity

OUT=ROOT/'docs/verification/model-page-tabs-20261110'
OUT.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name
def main():
    a=login('admin');fixtures=FixtureCleanup();menus=[];prefix='tabcheck_'+uuid.uuid4().hex[:8]
    def req(method,path,body=None,session=None):
        r=call(session or a,method,'/api'+path,**({'json':body} if body is not None else {}));r.encoding='utf8'
        assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json() if r.content else None
    def grant(resource,uid,enabled=True):
        g=req('GET','/admin/access/resources/'+resource);r=g['resource']
        rules=[x for x in g['rules'] if x['subjectId']!=uid]
        if enabled:rules.append(dict(subjectType='USER',subjectId=uid,minLevel=0,maxLevel=100,includeDescendants=False))
        req('PUT','/admin/access/resources/'+resource,dict(name=r['name'],enabled=r['enabled'],minLevel=r['minLevel'],version=r['version'],rules=rules))
    def save(mid,cfg):
        nav=req('GET',f'/admin/models/{mid}/view-navigation')
        return req('PUT',f'/admin/models/{mid}/view-navigation',dict(version=nav['version'],configuration=cfg))
    def page(vid,key,mode='INLINE'):
        return dict(id=vid,name={'other':'任务台账页面','portal':'研发门户页面','system':'公告页面','management':'建模管理页面','window':'独立窗口页面'}.get(vid,vid),type='PAGE',columns=[],content=dict(pageKey=key,openMode=mode))
    src=prefix+'_src';dst=prefix+'_dst'
    try:
        cat=req('GET','/admin/models/rd_project')['category_id']
        base=dict(titleField='title',fields=[dict(key='title',label='名称',type='text',required=True,width=1,options=[]),dict(key='state',label='状态',type='select',required=False,width=1,options=['待办','完成'])],workspace=dict(views=[dict(id='main',name='全部记录',type='LIST',columns=['title','state']),dict(id='board',name='状态看板',type='BOARD',groupField='state',columns=['title'])],metrics=[dict(id='total',label='记录总数',source='SELF',op='COUNT')],relations=[]))
        for mid in [src,dst]:
            m=req('POST','/admin/models',dict(id=mid,name='TEMP 页签验收 '+mid,description='Temporary acceptance only',categoryId=cat,schema=base));fixtures.register('models',mid)
            req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))
            menu=req('POST','/admin/menus',dict(name='TEMP 页签验收',kind='TOP_MENU',parentId=None,pageKey='model:'+mid,icon='grid',sortOrder=9999,enabled=True,minLevel=0,description='Temporary acceptance only',displayArea='HIDDEN'))
            menus.append(menu['id'])
            save(mid,dict(mode='MODEL',showTabs=True,showCounts=False,views=cp(base['workspace']['views'])))
        menu=req('POST','/admin/menus',dict(name='TEMP 管理页签验收',kind='TOP_MENU',parentId=None,pageKey='management:models',icon='grid',sortOrder=9999,enabled=True,minLevel=0,description='Temporary acceptance only',displayArea='HIDDEN'));menus.append(menu['id'])
        catalog=req('GET',f'/admin/models/{src}/view-navigation/pages')['items']
        check('Catalogue includes all four target groups',{x['kind'] for x in catalog}=={'MODEL','PORTAL','SYSTEM','MANAGEMENT'})
        check('Catalogue excludes source self-embedding',not any(x['key'] in ['model:'+src,'model-view:'+src+':main'] for x in catalog))
        check('Catalogue contains live target views',any(x['key']=='model-view:'+dst+':board' for x in catalog))
        portal='3a998f10-4288-4d88-9d4c-4a509bbbbeab'
        cfg=dict(mode='MODEL',showTabs=True,showCounts=True,views=cp(base['workspace']['views'])+[page('other','model-view:'+dst+':board'),page('portal','portal:'+portal),page('system','notices'),page('management','management:models'),page('window','documents','NEW_WINDOW')])
        nav=save(src,cfg)
        check('Saved page navigation roundtrips',nav['configuration']==cfg)
        check('Form release is unchanged',req('GET','/admin/models/'+src)['published_version']==1)
        check('Stale save returns conflict',call(a,'PUT',f'/api/admin/models/{src}/view-navigation',json=dict(version=nav['version']-1,configuration=cfg)).status_code==409)
        for key in ['model:'+src,'javascript:alert(1)','/documents','not_registered','model:missing_model']:
            bad=cp(cfg);bad['views'][2]['content']['pageKey']=key
            r=call(a,'PUT',f'/api/admin/models/{src}/view-navigation',json=dict(version=nav['version'],configuration=bad))
            check('Invalid target rejected '+key,r.status_code in (400,404))
        for vid,path in [('other','/ledger/'+dst),('portal','/portals/'+portal),('system','/notices'),('management','/manage/models'),('window','/documents')]:
            check('Resolved registered page '+vid,req('GET',f'/models/{src}/workspaces/{vid}/page')['path']==path)
        check('Target view is preserved',req('GET',f'/models/{src}/workspaces/other/page')['view']=='board')
        check('Page tabs never return source ledger counts',{i['id'] for i in req('GET',f'/models/{src}/workspaces/main/tabs')['items']}=={'main','board'})
        for endpoint in ['records','metrics']:
            check('Source '+endpoint+' is not mislabeled as page data',call(a,'GET',f'/api/models/{src}/workspaces/other/'+endpoint).status_code==400)
        for size in [10,50,100,1000]:check('Backend page size '+str(size),req('GET',f'/models/{src}/workspaces/main/records?pageSize={size}')['pageSize']==size)
        with employee_identity(a) as (uid,employee):
            for resource in [menus[0],'model:'+src+':read']:grant(resource,uid)
            check('Source-only employee cannot resolve target',call(employee,'GET',f'/api/models/{src}/workspaces/other/page').status_code==403)
            check('Unauthorized target tab is omitted','other' not in [v['id'] for v in req('GET',f'/models/{src}/workspaces/main',session=employee)['schema']['workspace']['views']])
            for resource in [menus[1],'model:'+dst+':read']:grant(resource,uid)
            check('Explicit target permission allows page',req('GET',f'/models/{src}/workspaces/other/page',session=employee)['path']=='/ledger/'+dst)
            grant(menus[1],uid,False)
            check('Target revocation applies without logging out',call(employee,'GET',f'/api/models/{src}/workspaces/other/page').status_code==403)
            for resource in [menus[0],'model:'+src+':read','model:'+dst+':read']:grant(resource,uid,False)
        nested=cp(cfg);nested['views'][2]['content']['pageKey']='model:'+dst
        save(src,nested)
        target_cfg=dict(mode='MODEL',showTabs=True,showCounts=False,views=[page('main','notices')])
        save(dst,target_cfg)
        check('Later target change cannot create recursive embedding',call(a,'GET',f'/api/models/{src}/workspaces/other/page').status_code==400)
        save(dst,dict(mode='MODEL',showTabs=True,showCounts=False,views=cp(base['workspace']['views'])))
        save(src,cfg)
        if '--browser' in sys.argv:
            import model_page_tabs_browser
            model_page_tabs_browser.run(src,dst)
        check('Formal project navigation remains model-owned',req('GET','/admin/models/rd_project/view-navigation')['configuration']['mode']=='MODEL')
    finally:
        for mid in reversed(menus):
            r=call(a,'GET','/api/admin/menus/'+mid)
            if r.status_code==200:
                d=call(a,'DELETE','/api/admin/menus/'+mid,params={'version':r.json()['version']});assert d.status_code in (200,204),d.text[:200]
        fixtures.cleanup()
        OUT.joinpath('http-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':main()
