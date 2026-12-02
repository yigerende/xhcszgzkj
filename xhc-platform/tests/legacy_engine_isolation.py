"""Run reviewed older assertions with disposable identities and exact-ID cleanup.

No assertion/status-code rewrites. Never enables the historical employee account.
Shared grants keep their existing rules; cleanup removes only the disposable user.
"""
import ast
import json
from pathlib import Path
import sys

import smoke
import category_fixtures
from fixture_cleanup import FixtureCleanup
from research_test_identity import employee_identity

ALLOWED = {'model_layout_acceptance','engine_routing_linkage_acceptance',
           'node_configuration_acceptance','engine_extensions_acceptance',
           'engine_deep_acceptance','workflow_document_acceptance'}


def run_isolated(name, output):
    if name not in ALLOWED:
        raise ValueError('Unreviewed legacy suite')
    output.mkdir(parents=True, exist_ok=True)
    original_call, original_login = smoke.call, smoke.login
    admin=original_login('admin');fixtures=FixtureCleanup();extensions=set();grants=set()
    def raw(method,path,body=None):
        r=original_call(admin,method,path,**({'json':body} if body is not None else {}))
        assert r.status_code==200,(path,r.status_code,r.text[:250])
        return r.json() if r.content else None
    known=set(x['id'] for x in __import__('fixture_cleanup').rows('SELECT id FROM access_resource'))
    original_category=category_fixtures.category_id
    categories={k:raw('GET',p)['category_id'] for k,p in [('models','/api/admin/models/rd_request'),('flows','/api/admin/flow-designs/rd_initiation')]}
    with employee_identity(admin) as (who, employee):
        def request(session,method,path,**kwargs):
            if method=='PUT' and path.startswith('/api/admin/access/resources/'):
                resource=path.split('/resources/',1)[1]
                if resource in known:
                    current=raw('GET',path);body=dict(kwargs['json'])
                    body['rules']=[r for r in current['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]
                    body['rules'] += [r for r in kwargs['json'].get('rules',[]) if r['subjectType']=='USER' and r['subjectId']==who]
                    kwargs['json']=body;grants.add(resource)
            response=original_call(session,method,path,**kwargs)
            if response.status_code==200 and method=='POST':
                if path=='/api/admin/models':fixtures.register('models',response.json()['id'])
                elif path=='/api/admin/flow-designs':fixtures.register('flows',response.json()['id'])
                elif path=='/api/admin/form-extensions':extensions.add(response.json()['id'])
                elif path=='/api/flows/runs':fixtures.register('runs',response.json()['id'])
            return response
        smoke.call=request
        smoke.login=lambda user: employee if user in ['employee',who] else original_login(user)
        category_fixtures.category_id=lambda kind: categories[kind]
        source=smoke.ROOT/'tests'/(name+'.py')
        tree=ast.parse(source.read_text('utf8'))
        class Adapt(ast.NodeTransformer):
            def visit_Constant(self,node):
                if isinstance(node.value,str):
                    if node.value=='employee':node.value=who
                    elif "='employee'" in node.value:node.value=node.value.replace("='employee'","='"+who+"'")
                return node
            def visit_Assign(self,node):
                node=self.generic_visit(node)
                if any(isinstance(t,ast.Name) and t.id in ['OUT','out'] for t in node.targets):
                    node.value=ast.Call(func=ast.Name(id='_RegressionPath',ctx=ast.Load()),args=[ast.Constant(str(output))],keywords=[])
                return node
        try:
            scope=dict(__name__='__main__',__file__=str(source),_RegressionPath=Path)
            exec(compile(ast.fix_missing_locations(Adapt().visit(tree)),str(source),'exec'),scope)
        finally:
            smoke.call=original_call;smoke.login=original_login;category_fixtures.category_id=original_category
            for resource in grants:
                current=raw('GET','/api/admin/access/resources/'+resource)
                raw('PUT','/api/admin/access/resources/'+resource,{**current['resource'],'rules':[r for r in current['rules'] if not(r['subjectType']=='USER' and r['subjectId']==who)]})
            fixtures.cleanup()
            for sid in extensions:
                script=raw('GET','/api/admin/form-extensions/'+sid)
                if script['enabled']:raw('PUT','/api/admin/form-extensions/'+sid+'/state',dict(version=script['version'],enabled=False))
            (output/'cleanup.json').write_text(json.dumps(dict(manifest=str(fixtures.path),temporaryUser=who,extensionsDisabled=sorted(extensions),sharedGrantsRemoved=True),indent=2),'utf8')
            print('PASS Legacy exact-ID cleanup; temporary identity disabled on exit',flush=True)
