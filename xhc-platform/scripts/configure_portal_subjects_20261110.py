"""Audited incremental CEO subject analysis and department portal consolidation."""
import json,sys
from pathlib import Path
from copy import deepcopy as cp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/research-optimization-20261110'
OUT=ROOT/'configurations/research/portal-subjects-20261110.json'
BEFORE=json.loads((LOCAL/'portal-consolidation-before.json').read_text('utf-8'))
CEO=json.loads((LOCAL/'ceo-scope-before.json').read_text('utf-8'))
MENUS=json.loads((LOCAL/'portal-consolidation-menus-before.json').read_text('utf-8'))
RECEIPT=LOCAL/'portal-subjects-receipt.json'

def union(*groups):
    result=[]
    for group in groups:
        for item in group:
            if item not in result:result.append(cp(item))
    return result

def restrict(w,source):
    assert not w.get('audience'),'Explicit narrower widget audience requires individual review'
    w['audience']=cp(source['audience'])

def consolidated(name,sources):
    original=BEFORE[name]['configuration'];c=cp(original)
    for w in c['widgets']:restrict(w,original)
    c['audience']=union(original['audience'],*(BEFORE[n]['configuration']['audience'] for n in sources))
    for source,prefix,pages,mapping in sources.values():
        src=BEFORE[source]['configuration'];c['pages'].extend(pages)
        for item in src['widgets']:
            w=cp(item);restrict(w,src);w['id']=prefix+w['id'];w['pageId']=mapping[w['pageId']];w['mobileOrder']=len(c['widgets']);c['widgets'].append(w)
    assert len(c['pages'])<=8 and len(c['widgets'])<=64
    return c

def build():
    # Source audience remains on every imported widget. Wider portal access does not widen widget access.
    hr=consolidated('人事门户',{'绩效管理工作台':('绩效管理工作台','pm_',[
        dict(id='performance',title='绩效管理'),dict(id='evaluation',title='评价与校准'),dict(id='development',title='结果与发展')],
        dict(overview='performance',evaluation='evaluation',development='development'))})
    marketing=consolidated('营销门户',{
        '营销业务工作台':('营销业务工作台','sales_',[
            dict(id='saleswork',title='业务工作台')],dict(main='saleswork',business='business',insight='insight')),
        '营销管理门户':('营销管理门户','manager_',[
            dict(id='management',title='管理分析')],dict(main='management',business='management',insight='management'))})
    marketing['banner']['subtitle']='客户、商机、需求与送样，一处协同；管理分析按权限展示。'
    configs={BEFORE['人事门户']['id']:hr,BEFORE['营销门户']['id']:marketing}
    for name in ['绩效管理工作台','营销业务工作台','营销管理门户']:
        c=cp(BEFORE[name]['configuration']);c['navigation']['standalone']=False;c['navigation']['featured']=False;c['autoAssign']=False;configs[BEFORE[name]['id']]=c
    ceo=cp(CEO['configuration'])
    for page in ceo['pages']:page['scopeEnabled']=page['id']!='main'
    person_fields={'rd_project':'manager','rd_task':'assignee','rd_hours':'person','rd_score':'person','rd_validation':'owner','rd_change':'owner','sc_request':'owner','sc_order':'owner','sc_shortage':'owner','hr_profile':'person','pay_calculation':'person','hr_performance':'person','hr_training_plan':'owner'}
    descriptions={'rd_project':'项目按研发负责人归属，不等同所有参与人。','rd_task':'任务按执行工程师归属。','rd_hours':'投入按实际工时人员归属。','rd_score':'积分按复核后的贡献人归属。','pay_calculation':'工资按受薪员工及核算部门归属。','hr_performance':'绩效按被考核员工归属。','hr_training_plan':'培训计划按培训负责人归属。'}
    def bind(kind,source):
        # Payment owner is the registering finance user: do not misattribute it to a salesperson.
        field='@owner' if kind=='crm' and source in ['customers','opportunities','orders'] else person_fields.get(source,'') if kind=='model' else ''
        return dict(scopePersonField=field,scopeDepartmentField='department' if source in ['hr_profile','pay_calculation'] else '',scopeNote=descriptions.get(source,'按业务负责人归属。' if field else '尚无可核对的部门或人员分摊依据。'))
    for w in ceo['widgets']:
        if w['pageId']=='main':continue
        for m in w.get('analysis',{}).get('metrics',[]):m.update(bind(m['sourceType'],m['sourceId']))
        if w['type'] in ['records','crmRecords']:w['recordScope']=bind('model' if w['type']=='records' else 'crm',w['sourceId'])
    configs[CEO['id']]=ceo
    return configs

def main():
    configs=build();OUT.write_text(json.dumps(configs,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared',len(configs),'portal configurations');return
    a=login('admin')
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:700]);return r.json()
    receipt=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else dict(portals={},menus={})
    def save():RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    expected={v['id']:v for v in BEFORE.values()};expected[CEO['id']]=CEO
    for pid,c in configs.items():
        old=receipt['portals'].get(pid)
        if old and old.get('published'):continue
        live=req('GET','/admin/portals/'+pid)
        if old:
            assert live['version']==old['saved']['version'],'Concurrent portal edit'
            saved=old['saved']
        else:
            assert live['version']==expected[pid]['version'],'Concurrent portal edit: '+c['name']
            saved=req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=c));receipt['portals'][pid]={'before':live,'saved':saved};save()
        pub=req('POST','/admin/portals/'+pid+'/publish',dict(version=saved['version']));receipt['portals'][pid]['published']=pub;save();print(c['name'],'V'+str(pub['publishedVersion']))
    targetnames=['人事门户','营销门户']
    for item in MENUS:
        old=item['menu'];mid=old['id']
        if mid in receipt['menus']:continue
        live=req('GET','/admin/menus/'+mid);assert live['version']==old['version'],'Concurrent menu edit'
        if old['name'] not in targetnames:
            body={k:live.get(k) for k in ['name','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description','version','linkUrl','displayArea']};body['displayArea']='HIDDEN'
            result=req('PUT','/admin/menus/'+mid,body)
        else:
            # Permit the combined portal entrance for its audience; original widgets keep original audience.
            c=configs[old['pageKey'][7:]];resource=req('GET','/admin/access/resources/'+mid)['resource']
            rules=[dict(subjectType=r['type'],subjectId=r['id'],includeDescendants=r['descendants'],minLevel=r['minLevel'],maxLevel=r['maxLevel']) for r in c['audience']]
            result=req('PUT','/admin/access/resources/'+mid,dict(name=resource['name'],version=resource['version'],enabled=resource['enabled'],minLevel=resource['minLevel'],rules=rules))
        receipt['menus'][mid]={'before':item,'result':result};save()
    print('Published configured scope and consolidated portals; old releases retained')

if __name__=='__main__':main()
