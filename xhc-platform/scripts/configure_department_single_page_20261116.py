"""User-requested single-page department portals; audited, receipt-protected update."""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/department-portals-20261116'
BASE=json.loads((LOCAL/'receipt.json').read_text('utf8'))
OUT=ROOT/'configurations/department-workplaces-single-page-20261116.json'

def main():
    configs={}
    for pid,entry in BASE.items():
        cfg=deepcopy(entry['published']['configuration'])
        cfg['pages']=[dict(id='main',title='工作首页',scopeEnabled=False)]
        for w in cfg['widgets']:
            w['pageId']='main'
            if w['id']=='daily_shortcuts':
                w['span']=4;w['appearance']['appsColumns']=3
            elif w['id']=='daily_tasks':
                w['span']=8;w['mode']='tasks';w['title']='我的待办';w['appearance']['caption']='当前需要我办理的审批事项'
            elif w['id']=='daily_calendar':w['span']=4
        records=[w for w in cfg['widgets'] if w['type'] in ['records','crmRecords']]
        if records:records[0]['span']=8
        configs[pid]=cfg
    OUT.write_text(json.dumps(configs,ensure_ascii=False,indent=2),'utf8')
    if '--apply' not in sys.argv:print('Prepared seven single-page layouts');return
    a=login('admin');path=LOCAL/'single-page-receipt.json';receipt=json.loads(path.read_text('utf8')) if path.exists() else {}
    def req(method,url,body=None):
        r=call(a,method,'/api'+url,**({'json':body} if body is not None else {}));assert r.status_code==200,(url,r.status_code,r.text[:400]);return r.json()
    def persist():path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf8')
    for pid,cfg in configs.items():
        entry=receipt.get(pid,{})
        if entry.get('published'):continue
        live=req('GET','/admin/portals/'+pid)
        assert live==entry.get('saved',BASE[pid]['published']),'Concurrent changes must be preserved: '+pid
        if not entry:
            entry={'saved':req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=cfg))};receipt[pid]=entry;persist()
        entry['published']=req('POST','/admin/portals/'+pid+'/publish',dict(version=entry['saved']['version']));persist()
        print(cfg['name'],'single-page V'+str(entry['published']['publishedVersion']))
    # Later user clarification: no internal tab bar; compact shortcut card.
    for pid,cfg in configs.items():
        entry=receipt[pid]
        if entry.get('compactPublished'):continue
        live=req('GET','/admin/portals/'+pid)
        assert live==entry.get('compactSaved',entry['published']),'Concurrent portal edit must be preserved'
        if not entry.get('compactSaved'):
            entry['compactSaved']=req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=cfg));persist()
        entry['compactPublished']=req('POST','/admin/portals/'+pid+'/publish',dict(version=entry['compactSaved']['version']));persist()
        print(cfg['name'],'compact single-page V'+str(entry['compactPublished']['publishedVersion']))

if __name__=='__main__':main()
