"""Live portal composition, audience separation and real Shanghai calendar boundaries."""
import json
import subprocess
import sys
from pathlib import Path
from smoke import ROOT, login, call
from research_test_identity import employee_identity
sys.path.insert(0, str(ROOT/'scripts'))
import dev

OUT=ROOT/'docs/verification/research-optimization-20261110'
LOCAL=ROOT/'.local/research-optimization-20261110'
before=json.loads((LOCAL/'portal-consolidation-before.json').read_text('utf-8'))
CEO='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
checks=[]

def check(name,ok):
    checks.append(dict(name=name,passed=bool(ok)))
    (OUT/'portal-subjects-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf-8')
    print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    assert ok,name

def req(s,path):
    r=call(s,'GET','/api'+path)
    assert r.status_code==200,(path,r.status_code,r.text[:200])
    return r.json()

def layout(s,name):return req(s,'/portal/layout?portalId='+before[name]['id'])['configuration']

def main():
    a=login('admin')
    hr=layout(a,'人事门户');marketing=layout(a,'营销门户')
    check('Performance is included in HR portal',len(hr['widgets'])==27 and {'performance','evaluation','development'}<={p['id'] for p in hr['pages']})
    check('Marketing business and management share one configured portal',len(marketing['widgets'])==38 and {'saleswork','management'}<={p['id'] for p in marketing['pages']})
    options=req(a,'/portal/options?pageSize=1000')['items']
    removed={before[n]['id'] for n in ['绩效管理工作台','营销业务工作台','营销管理门户']}
    check('Duplicate standalone entries removed from portal chooser',removed.isdisjoint({p['id'] for p in options}))
    menus=json.loads((LOCAL/'portal-consolidation-menus-before.json').read_text('utf-8'))
    for item in menus:
        old=item['menu']
        if old['name'] in ['绩效管理工作台','营销业务工作台','营销管理门户']:
            m=req(a,'/admin/menus/'+old['id'])
            check('Duplicate menu hidden: '+old['name'],m['displayArea']=='HIDDEN' and m['enabled']==old['enabled'])
    ceo=req(a,'/portal/layout?portalId='+CEO)['configuration']
    check('CEO overview remains company-wide and other tabs enable subjects',all(p.get('scopeEnabled',False)==(p['id']!='main') for p in ceo['pages']))
    for role,prefix,name in [('MK_SALES','sales_','营销门户'),('MK_EXECUTIVE','manager_','营销门户'),('PM_OPERATOR','pm_','人事门户')]:
        with employee_identity(a,['EMPLOYEE',role]) as (uid,s):
            c=layout(s,name)
            check(role+' only receives original authorized widget audience',bool(c['widgets']) and all(w['id'].startswith(prefix) for w in c['widgets']))
            check(role+' has no empty unauthorized tabs',all(any(w['pageId']==p['id'] for w in c['widgets']) for p in c['pages']))
            visible=req(s,'/portal/options?pageSize=1000')['items']
            check(role+' enters merged portal without duplicate choices',before[name]['id'] in {p['id'] for p in visible} and removed.isdisjoint({p['id'] for p in visible}))
            if role=='MK_SALES':
                widget=next(w for w in marketing['widgets'] if w['id'].startswith('manager_') and w['type'] in ['kpi','ranking','composition','trend'])
                r=call(s,'GET',f'/api/portal/{before[name]["id"]}/analytics/{widget["id"]}?from=2026-01-01&to=2026-12-31')
                check('Salesperson cannot request management metrics by guessed URL',r.status_code in [403,404])
    # Execute the real shared TypeScript helper, not a second implementation of calendar math.
    code="""
const fs=require('fs'),ts=require('typescript'),vm=require('vm');
const source=ts.transpileModule(fs.readFileSync('packages/shared/portal-period.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
const sandbox={exports:{},Intl,Date};vm.runInNewContext(source,sandbox);const period=sandbox.exports.portalPeriod;
process.stdout.write(JSON.stringify([
 ['Shanghai current week',period('week',new Date('2026-11-10T03:00:00Z')),{from:'2026-11-09',to:'2026-11-10'}],
 ['Sunday stays in preceding week',period('week',new Date('2026-11-08T15:59:00Z')),{from:'2026-11-02',to:'2026-11-08'}],
 ['Shanghai Monday rollover',period('week',new Date('2026-11-08T16:00:00Z')),{from:'2026-11-09',to:'2026-11-09'}],
 ['Week spans calendar year',period('week',new Date('2027-01-01T04:00:00Z')),{from:'2026-12-28',to:'2027-01-01'}],
 ['Quarter and month unchanged',period('quarter',new Date('2026-11-10T03:00:00Z')),{from:'2026-10-01',to:'2026-11-10'}]
]));
"""
    output=subprocess.run([str(Path(dev.tools()['node'])/'node.exe'),'-e',code],cwd=ROOT,capture_output=True,text=True,check=True).stdout
    for name,actual,expected in json.loads(output):check(name,actual==expected)

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
