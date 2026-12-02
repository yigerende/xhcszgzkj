"""Verify a mounted ledger editor cannot write models or workflow bindings.

Only exact temporary IDs and a disposable employee are modified. The current
company definitions and existing user grants are never rewritten.
"""
import json,uuid
from smoke import login,call,ROOT
from research_test_identity import employee_identity
from fixture_cleanup import FixtureCleanup

OUT=ROOT/'docs/verification/engine-separation-20261116/mount-checks.json'
checks=[]
def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    OUT.write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name

def main():
    admin=login('admin');fixtures=FixtureCleanup();menu=None;granted=[]
    model='splitmount_'+uuid.uuid4().hex[:8]
    def req(method,path,body=None,session=None,status=200):
        r=call(session or admin,method,'/api'+path,**({'json':body} if body is not None else {}))
        assert r.status_code==status,(path,r.status_code,r.text[:400])
        return r.json() if r.content else None
    def grant(resource,who,enabled=True):
        endpoint='/admin/access/resources/'+resource
        current=req('GET',endpoint)
        rules=[r for r in current['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
        if enabled:rules.append(dict(subjectType='USER',subjectId=who,includeDescendants=False,minLevel=0,maxLevel=100))
        req('PUT',endpoint,{**current['resource'],'rules':rules})
        if enabled and resource not in granted:granted.append(resource)
    try:
        category=req('GET','/admin/models/rd_request')['category_id']
        schema=dict(titleField='title',fields=[dict(key='title',label='标题',type='text',required=True,width=1,options=[])],workspace=dict(views=[dict(id='main',name='全部',type='LIST',columns=['title'])],relations=[],metrics=[]))
        definition=req('POST','/admin/models',dict(id=model,name='TEMP 台账挂载权限验证',description='Temporary engine acceptance',categoryId=category,schema=schema))
        fixtures.register('models',model)
        definition=req('POST','/admin/models/'+model+'/publish',dict(version=definition['version']))
        with employee_identity(admin,['EMPLOYEE']) as (who,employee):
            try:
                menu=req('POST','/admin/menus',dict(name='TEMP 独立台账配置',kind='TOP_MENU',parentId=None,pageKey='management:ledgers',icon='table',sortOrder=9999,enabled=True,minLevel=0,description='Disposable acceptance menu'))
                for resource in ['models:read','models:write','models:publish','permissions:write','flows:read','flows:write','flows:publish',menu['id']]:grant(resource,who)
                req('GET','/auth/navigation?path=/manage/ledgers',session=employee)
                config=req('GET','/admin/ledgers/'+model,session=employee)
                saved=req('PUT','/admin/ledgers/'+model,dict(version=config['version'],modelVersion=config['modelVersion'],configuration=config['configuration']),session=employee)
                check('Non-admin mounted ledger supports independent save',saved['version']==1)
                req('GET','/admin/models/'+model+'/versions/1',session=employee)
                check('Source model is a read-only mounted dependency',True)
                req('PUT','/admin/models/'+model,dict(name=definition['name'],description=definition['description'],version=definition['version'],schema=definition['schema']),session=employee,status=403)
                req('PUT','/admin/flow-entry-bindings/'+model,dict(version=0,configuration=dict(workflowId='',createWorkflow='')),session=employee,status=403)
                check('Ledger mount cannot write source model or workflow binding despite domain grants',True)
                nav=req('GET','/admin/ledgers/'+model+'/view-navigation',session=employee)
                req('GET','/admin/ledgers/'+model+'/view-navigation/pages',session=employee)
                nav['configuration']['mode']='MODEL'
                req('PUT','/admin/ledgers/'+model+'/view-navigation',nav,session=employee)
                check('Mounted ledger can configure its independently authorized views',True)
                grant(menu['id'],who,False)
                req('GET','/admin/ledgers/'+model,session=employee,status=403)
                check('Removing menu grant blocks the existing session immediately',True)
            finally:
                for resource in reversed(granted):grant(resource,who,False)
                if menu:
                    current=req('GET','/admin/menus/'+menu['id'])
                    req('DELETE','/admin/menus/'+menu['id']+'?version='+str(current['version']))
                    menu=None
    finally:
        fixtures.cleanup()
        check('Temporary menu, grants and model cleaned; temporary account disabled',menu is None)

if __name__=='__main__':main()
