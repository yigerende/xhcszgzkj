"""Explicit, audited compact portal headers and AI assistant brand configuration."""
import json
import sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
from audit import sql
LOCAL=ROOT/'.local/research-optimization-20261110'
RECEIPT=LOCAL/'portal-polish-receipt.json'

def main():
    a=login('admin')
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}))
        assert r.status_code==200,(path,r.status_code,r.text[:400])
        return r.json()
    receipt=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {'portals':{}}
    def save():RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    options=req('GET','/portal/options?pageSize=1000')['items']
    for item in options:
        pid=item['id']
        if receipt['portals'].get(pid,{}).get('published'):continue
        p=req('GET','/admin/portals/'+pid);c=p['configuration']
        if c.get('layoutStyle')!='workplace' or c.get('banner',{}).get('visible') is False:continue
        old=receipt['portals'].get(pid)
        if old:
            assert p['version']==old['saved']['version'],'Concurrent portal edit'
        else:
            assert sql("SELECT (p.draft=r.configuration)::text FROM portal_template p JOIN portal_release r ON r.template_id=p.id AND r.version=p.published_version WHERE p.id='"+pid+"'")=='true','Unpublished portal changes: '+c['name']
            new=deepcopy(c);new['banner']['density']='slim';new['banner']['motion']=True
            saved=req('PUT','/admin/portals/'+pid,dict(version=p['version'],configuration=new))
            receipt['portals'][pid]={'before':p,'saved':saved};save()
        saved=receipt['portals'][pid]['saved']
        pub=req('POST','/admin/portals/'+pid+'/publish',dict(version=saved['version']))
        receipt['portals'][pid]['published']=pub;save();print(c['name'],'V'+str(pub['publishedVersion']))
    if 'branding' not in receipt:
        old=req('GET','/admin/branding')
        settings={k:old[k] for k in ['assistantName','assistantMark','assistantTheme','assistantMotion','faviconMark','faviconTheme']}
        settings['assistantMark']='AI';settings['assistantMotion']=True
        new=req('PUT','/admin/branding',dict(version=old['version'],settings=settings,clearAssistantImage=True))
        receipt['branding']={'before':old,'saved':new};save()
        print('Configured AI assistant mark; existing favicon retained')

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
