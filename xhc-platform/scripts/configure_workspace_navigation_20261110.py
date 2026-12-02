"""Apply the user's workspace navigation through existing audited configuration APIs."""
import copy
import json
import sys
from pathlib import Path
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
OUT=ROOT/'.local/workspace-navigation-20261110'
OUT.mkdir(exist_ok=True)
RECEIPT=OUT/'receipt.json'
state=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {'operations':{},'requests':[]}
admin=None

def save():RECEIPT.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf-8')
def req(method,path,body=None):
    r=call(admin,method,'/api'+path,**({'json':body} if body is not None else {}))
    if r.status_code!=200:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:200]}')
    if method!='GET':state['requests'].append(dict(method=method,path=path,requestId=r.headers.get('X-Request-Id')));save()
    return r.json()
def menus():return req('GET','/admin/menus')
def edit(item,**changes):
    current=req('GET','/admin/menus/'+quote(item['id'],safe=''))
    if all(current.get(k)==v for k,v in changes.items()):return current
    current.update(changes);req('PUT','/admin/menus/'+quote(item['id'],safe=''),current)
    return req('GET','/admin/menus/'+quote(item['id'],safe=''))
def move(item,parent,before=None):
    latest=menus()
    req('POST','/admin/menus/move',dict(id=item['id'],parentId=parent,beforeId=before,versions=[dict(id=m['id'],version=m['version']) for m in latest]))

def main():
    global admin
    admin=login('admin')
    if 'before' not in state:
        state['before']={'menus':menus(),'portals':{p['id']:req('GET','/admin/portals/'+p['id']) for p in req('GET','/admin/portals?pageSize=1000')['items']}}
        save()
    for key in ['notices','calendar','documents','messages']:
        m=next(m for m in menus() if m['pageKey']==key)
        edit(m,displayArea='HIDDEN' if key=='messages' else 'HEADER',**({'icon':'megaphone'} if key=='notices' else {}))
    items=menus();self_service=next(m for m in items if m['name']=='员工自助')
    if self_service['parentId'] is not None:
        applications=next(m for m in items if m['id']=='menu:applications')
        following=next((m for m in items if m['kind']=='TOP_MENU' and m['sortOrder']>applications['sortOrder']),None)
        move(self_service,None,following['id'] if following else None)
    home=next(m for m in menus() if m['pageKey']=='home');edit(home,name='员工门户',sortOrder=0)
    portals=[p for p in state['before']['portals'].values() if p['configuration'].get('navigation',{}).get('showEntries')]
    portals.sort(key=lambda p:(not p['configuration'].get('isDefault'),p['configuration'].get('navigation',{}).get('sortOrder',100),p['configuration']['name']))
    for index,portal in enumerate(portals):
        pid=portal['id'];c=portal['configuration'];nav=c['navigation']
        if not c.get('isDefault'):
            existing=next((m for m in menus() if m['pageKey']=='portal:'+pid),None)
            if existing is None:
                result=req('POST','/admin/menus',dict(name=c['name'],kind='SIDE_MENU',parentId='menu:home',pageKey='portal:'+pid,icon=nav['icon'],sortOrder=(index+1)*10,enabled=True,minLevel=0,description=nav.get('description',''),displayArea='NAVIGATION'))
                existing=req('GET','/admin/menus/'+result['id'])
                rule_path='/admin/access/resources/'+result['id'];access=req('GET',rule_path)
                rules=[]
                for a in c['audience']:
                    rule=dict(subjectType=a['type'],subjectId=a['id'],includeDescendants=a['descendants'],minLevel=a['minLevel'],maxLevel=a['maxLevel'])
                    if rule not in rules:rules.append(rule)
                req('PUT',rule_path,dict(name=existing['name'],enabled=True,minLevel=0,version=access['resource']['version'],rules=rules))
            elif existing['parentId']!='menu:home':
                move(existing,'menu:home')
            edit(existing,name=c['name'],icon=nav['icon'],sortOrder=(index+1)*10)
        current=req('GET','/admin/portals/'+pid)
        if current['configuration']['navigation'].get('placement')!='sidebar':
            config=copy.deepcopy(current['configuration']);config['navigation']['placement']='sidebar'
            saved=req('PUT','/admin/portals/'+pid,dict(version=current['version'],configuration=config))
            published=req('POST','/admin/portals/'+pid+'/publish',dict(version=saved['version']))
            state['operations'][pid]={'publishedVersion':published['publishedVersion']};save()
    state['complete']=True;save();print('Workspace navigation configured; portal contents and audiences retained.')

if __name__=='__main__':main()
