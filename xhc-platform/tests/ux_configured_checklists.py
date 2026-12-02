"""Exercise configured predecessor integrity and a real local payroll batch with precise cleanup."""
import uuid
from concurrent.futures import ThreadPoolExecutor
from engine_regression_support import EngineCase, field
from smoke import ROOT,call

OUT=ROOT/'docs/verification/system-ux-optimization-20261119/configured-checklists'

def check_graph(t):
    mid=t.tag+'_dependency'
    fields=[field('title'),field('project'),field('parent','reference',config=dict(source='MODEL',target=mid))]
    t.model('dependency',dict(titleField='title',fields=fields,constraints=[
        dict(type='PREDECESSOR',reference='parent',field='project',message='前置事项须同组且无环')]))
    t.menu(mid)
    def record(title,group):
        return t.record(mid,dict(title=title,project=group))
    def set_parent(record,parent):
        return call(t.a,'PUT','/api/models/'+mid+'/records/'+record['id'],json=dict(
            version=record['version'],data={**record['data'],'parent':dict(id=parent['id'],label=parent['data']['title'])}))
    first,second,third=record('first','A'),record('second','A'),record('third','B')
    t.check('Self-reference rejected',set_parent(first,first).status_code==409)
    t.check('Cross-project dependency rejected',set_parent(first,third).status_code==409)
    with ThreadPoolExecutor(max_workers=2) as pool:
        vals=list(pool.map(lambda pair:set_parent(*pair).status_code,[(first,second),(second,first)]))
    t.check('Concurrent opposite edges allow exactly one dependency',sorted(vals)==[200,409])

def check_payroll(t):
    who,u=t.employee()
    api='/models/'
    def add(mid,data):
        version=t.req('GET','/admin/models/'+mid)['published_version']
        r=t.req('POST',api+mid+'/records',dict(schemaVersion=version,data=data,requestId=str(uuid.uuid4())))
        t.fx.register('records',r['id'])
        return r
    user=next(x for x in t.req('GET','/admin/users') if x['username']==who)
    group=t.tag
    profile=add('hr_profile',dict(title=group,person={'id':who,'label':who},employee_no=group,department={'id':user['orgId'],'label':'TEMP'},employment='试用',status='在职',join_date='2026-01-01',group=group))
    batch=add('pay_batch',dict(title=group,period='2026-10',group=group,basis='临时验收'))
    endpoint=api+'pay_batch/records/'+batch['id']+'/actions/pay_build_checklist'
    body=dict(actionVersion=1,recordVersion=batch['version'],requestId=str(uuid.uuid4()))
    receipt=t.req('POST',endpoint,body);ids=receipt['created']['checks']['ids']
    for i in ids:t.fx.register('records',i)
    t.check('Batch creates one review row per eligible roster entry',len(ids)==1)
    t.check('Replayed generation returns the same review row',t.req('POST',endpoint,body)==receipt)
    result=t.req('GET',api+'pay_person_check/records/'+ids[0])
    data=result['data']
    t.check('Missing standard, attendance and receipt appear on the correct employee',data['person']['id']==who and all(data[k]==0 for k in ['standard_count','overlap_count','attendance_count','calc_count','result_count','payment_count']))
    t.check('Ordinary employee cannot view payroll checklist',call(u,'GET','/api'+api+'pay_person_check/records/'+ids[0]).status_code in (403,404))
    t.check('Payroll batch opens the configured review ledger',any(x['model']=='pay_person_check' for x in t.req('GET','/admin/ledgers/pay_batch')['configuration']['workspace']['relations']))
    t.check('R&D task opens the configured dependency ledger',any(x['model']=='rd_task_dependency' for x in t.req('GET','/admin/ledgers/rd_task')['configuration']['workspace']['relations']))

if __name__=='__main__':
    with EngineCase(OUT) as t:
        check_graph(t)
        check_payroll(t)
