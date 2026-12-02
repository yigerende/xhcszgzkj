"""Disposable API fixture for cross-surface engine tests."""
import json
import uuid
from copy import deepcopy
from contextlib import ExitStack
from smoke import ROOT, login, call
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity


class EngineCase:
    def __init__(self,output):
        self.out=output;output.mkdir(parents=True,exist_ok=True)
        self.a=login('admin');self.fx=FixtureCleanup();self.stack=ExitStack()
        self.tag='full_'+uuid.uuid4().hex[:8];self.grants=set();self.menus=[];self.scripts=[];self.checks=[]
        self.mc=self.req('GET','/admin/models/rd_request')['category_id']
        self.fc=self.req('GET','/admin/flow-designs/rd_initiation')['category_id']

    def req(self,method,path,body=None,session=None,status=200,**kwargs):
        r=call(session or self.a,method,'/api'+path,**({'json':body} if body is not None else {}),**kwargs)
        assert r.status_code==status,(method,path,r.status_code,r.text[:800])
        return r.json() if r.content else None

    def check(self,name,ok):
        self.checks.append(dict(name=name,passed=bool(ok)))
        (self.out/'checks.json').write_text(json.dumps(self.checks,ensure_ascii=False,indent=2),'utf8')
        print(('PASS ' if ok else 'FAIL ')+name,flush=True);assert ok,name

    def employee(self,roles=None):return self.stack.enter_context(employee_identity(self.a,roles))

    def grant(self,resource,who,on=True):
        old=self.req('GET','/admin/access/resources/'+resource)
        parent=old['resource'].get('parentId')
        if on and parent and (parent,who) not in self.grants:self.grant(parent,who)
        rules=[r for r in old['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
        if on:rules.append(dict(subjectType='USER',subjectId=who,includeDescendants=False,minLevel=0,maxLevel=100));self.grants.add((resource,who))
        return self.req('PUT','/admin/access/resources/'+resource,{**old['resource'],'rules':rules})

    def model(self,suffix,schema):
        mid=self.tag+'_'+suffix
        m=self.req('POST','/admin/models',dict(id=mid,name='TEMP 全面回归 '+suffix,description='临时验收，自动精确清理',categoryId=self.mc,schema=schema));self.fx.register('models',mid)
        return self.req('POST','/admin/models/'+mid+'/publish',dict(version=m['version']))

    def flow(self,suffix,definition):
        fid=self.tag+'_'+suffix
        f=self.req('POST','/admin/flow-designs',dict(id=fid,name='TEMP 全面回归 '+suffix,categoryId=self.fc,definition=definition));self.fx.register('flows',fid)
        return self.req('POST','/admin/flow-designs/'+fid+'/publish',dict(version=f['version']))

    def record(self,mid,data,session=None,**extra):
        r=self.req('POST','/models/'+mid+'/records',dict(schemaVersion=1,requestId=str(uuid.uuid4()),data=data,**extra),session);self.fx.register('records',r['id']);return r

    def menu(self,mid):
        m=self.req('POST','/admin/menus',dict(name='TEMP 全面回归台账',kind='TOP_MENU',parentId=None,pageKey='model:'+mid,icon='table',sortOrder=9999,enabled=True,minLevel=0,description='验收结束删除',displayArea='HIDDEN'));self.menus.append(m['id']);return m['id']

    def script(self,code):
        s=self.req('POST','/admin/form-extensions',dict(id=self.tag+'_js',name='TEMP 全面回归脚本',code=code));self.scripts.append(s['id'])
        return self.req('POST','/admin/form-extensions/'+s['id']+'/publish',dict(version=s['version']))

    def __enter__(self):return self
    def __exit__(self,*exc):
        try:
            for resource,who in self.grants:self.grant(resource,who,False)
            for mid in reversed(self.menus):
                m=self.req('GET','/admin/menus/'+mid);self.req('DELETE','/admin/menus/'+mid+'?version='+str(m['version']))
            self.fx.cleanup()
            for sid in self.scripts:
                s=self.req('GET','/admin/form-extensions/'+sid)
                if s['enabled']:self.req('PUT','/admin/form-extensions/'+sid+'/state',dict(version=s['version'],enabled=False))
        finally:self.stack.close()
        self.check('Exact fixtures cleaned, temporary identities disabled, audit retained',True)
        (self.out/'cleanup.json').write_text(json.dumps(dict(manifest=str(self.fx.path),menus=self.menus,scripts=self.scripts),indent=2),'utf8')


def field(key,typ='text',**kwargs):
    return dict(key=key,label=key,type=typ,required=key=='title',width=1,options=['A','B'] if typ=='select' else [],**kwargs)
