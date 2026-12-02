"""Add one CEO R&D tab using configured, authorized, live aggregate widgets."""
import json,sys
from pathlib import Path
from copy import deepcopy as cp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/research-optimization-20261110'
BEFORE=json.loads((LOCAL/'ceo-before.json').read_text('utf-8'))
RECEIPT=LOCAL/'ceo-receipt.json'
def measure(id,label,model,version,field='',unit='项',filters=None,period=False,date='@created'):
    note=('已确认记录的'+('积分' if unit=='分' else '工时')+'合计；按业务日期统计。') if field else ('当前'+('已完成验收任务数。' if (filters or {}).get('status')=='已完成' else '待验收任务数。' if (filters or {}).get('status')=='待验收' else '授权记录数；含可比历史版本。'))
    return dict(id=id,label=label,domain='research',sourceType='model',sourceId=model,schemaVersion=version,versionScope='compatible',aggregation='sum' if field else 'count',valueField=field,unit=unit,precision=2 if field else 0,timeMode='period' if period else 'snapshot',dateField=date,filters=[dict(field=k,value=v) for k,v in (filters or {}).items()],formulaNote=note,description='读取当前授权的业务台账，合并截至绑定发布版本的可比记录；排除归档。'+('按业务日期统计所选期间。' if period else '当前状态快照，不随期间累计。'))
def widget(id,type,title,span,order,**kw):
    return dict(id=id,type=type,title=title,pageId='research',span=span,mobileVisible=True,desktopVisible=True,mobileOrder=order,height=470 if type in ['ranking','composition','trend','records'] else 0,appearance=dict(icon='chart',accent='#3567bd',emphasis='primary' if type=='kpi' else 'standard'),**kw)
def configuration(base=None):
    c=cp(base or BEFORE['configuration'])
    if not any(p['id']=='research' for p in c['pages']):c['pages'].insert(2,dict(id='research',title='研发经营'))
    old={w['id']:w for w in c['widgets']}
    metrics=[measure('projects','研发项目','rd_project',3),measure('tasks','研发任务','rd_task',2),measure('accepted','已验收任务','rd_task',2,filters={'status':'已完成'}),measure('pending','待验收任务','rd_task',2,filters={'status':'待验收'}),measure('hours','已确认投入','rd_hours',3,'hours','h',{'status':'已确认'},True,'work_date'),measure('points','已确认积分','rd_score',1,'awarded_points','分',{'status':'已确认'},True,'confirmed_on')]
    overview=widget('research_overview','kpi','研发规模与执行',12,0,analysis=dict(metrics=metrics))
    overview['appearance']['caption']='项目与任务看当前状态；工时与积分按所选期间，仅纳入确认结果。'
    finance=cp(old['research']);finance['pageId']='research';finance['title']='项目经营 · 销售收入与成本';finance['mobileOrder']=1
    finance['analysis']['metrics']=finance['analysis']['metrics'][:1]
    finance['analysis']['metrics'][0]['formulaNote']='财务已复核研发费用合计；按会计期间统计。'
    for id,label,unit,note in [('rd_sales','项目实际销售收入','元','项目关联的不含税净收入；扣除销售退回。'),('rd_gross','项目销售毛利','元','不含税净收入 − 对应销售成本。'),('rd_margin','项目毛利率','%','项目销售毛利 ÷ 项目净收入 × 100%。'),('rd_input','项目研发投入','元','归属研发人工 ＋ 样品、测试等研发直接费；去重。'),('rd_contribution','扣除研发后的项目贡献','元','项目销售毛利 − 归属研发投入；不等于公司净利润。')]:
        finance['analysis']['metrics'].append(dict(id=id,label=label,domain='research',sourceType='pending',sourceId='',schemaVersion=0,aggregation='sum',valueField='',unit=unit,precision=2,timeMode='period',formulaNote=note,description='通用财务口径：先核对收入与销售成本形成毛利，再核对项目研发投入。项目归因、期间、币种及税口径必须一致；销售成本已含的人工/样品不重复计入研发投入。来源未接通不计算，分母为零显示不可计算。'))
    finance['appearance']['caption']='先看销售毛利，再看扣除研发投入后的贡献；不是用销售额直接评价研发。'
    stages=widget('research_tasks_mix','composition','研发项目阶段',6,2,analysis=dict(chart='donut',dimension='status',metrics=[measure('stage','项目数','rd_project',3)]))
    trend=widget('research_projects_trend','trend','立项与项目登记趋势',6,3,analysis=dict(chart='area',metrics=[measure('project_trend','登记项目数','rd_project',3,period=True)]))
    new=[overview,finance,stages,trend,
         widget('rd_ceo_hours','ranking','人效投入 · 人员确认工时',6,4,analysis=dict(chart='bar',dimension='person',metrics=[measure('hours_person','确认工时','rd_hours',3,'hours','h',{'status':'已确认'},True,'work_date')])),
         widget('rd_ceo_points','ranking','人效产出 · 人员确认积分',6,5,analysis=dict(chart='bar',dimension='person',metrics=[measure('points_person','确认积分','rd_score',1,'awarded_points','分',{'status':'已确认'},True,'confirmed_on')])),
         widget('rd_ceo_customers','ranking','客户研发项目分布',6,6,analysis=dict(chart='bar',dimension='customer',metrics=[measure('customer_projects','项目数','rd_project',3)])),
         widget('rd_ceo_projects','records','研发项目明细 · 查看排期与交付',6,7,sourceId='rd_project'),
         widget('rd_ceo_tasks','composition','任务状态 · 验收与返工',6,8,analysis=dict(chart='donut',dimension='status',metrics=[measure('task_status','任务数','rd_task',2)])),
         widget('rd_ceo_outcomes','composition','客户采用与量产进展',6,9,analysis=dict(chart='bar',dimension='commercial_stage',metrics=[measure('outcomes','项目数','rd_project',3)])),
         widget('rd_ceo_project_hours','ranking','项目投入 · 已确认工时',6,10,analysis=dict(chart='bar',dimension='project',metrics=[measure('project_hours','确认工时','rd_hours',3,'hours','h',{'status':'已确认'},True,'work_date')])),
         widget('rd_ceo_work_kinds','composition','返工与客户变更投入',6,11,analysis=dict(chart='donut',dimension='work_kind',metrics=[measure('work_kinds','确认工时','rd_hours',3,'hours','h',{'status':'已确认'},True,'work_date')])),
         widget('rd_ceo_validation','records','客户验证与采用证据',6,12,sourceId='rd_validation'),
         widget('rd_ceo_changes','records','变更、整改与阻塞跟进',6,13,sourceId='rd_change'),
         widget('rd_ceo_basis','text','阅读口径 · 电源方案技术支持业务',12,15,blocks=[dict(type='paragraph',text='同时观察交付效率、质量返工、客户采用与量产、销售毛利与研发回报、人员贡献。先对同类任务、同批项目比较，再看趋势。项目数量和销售额不能单独代表研发价值。'),dict(type='paragraph',text='难度积分沿用公司制度，是内部工作量口径。积分/工时须匹配同批验收任务的实际累计工时；收入和研发投入须匹配项目周期，不直接拿本月收入除本月研发费用。未验证项目不当作失败，取消项目保留投入和原因；共享方案及多人协作按批准规则分摊，不重复归因。')])]
    speed=measure('lead_days','任务平均完成周期','rd_task',2,'actual_start','天',{'status':'已完成'},True,'actual_end');speed.update(aggregation='durationDays',secondField='actual_end',formulaNote='已验收任务平均（实际完成日 − 开始日 ＋ 1）；自然日。')
    ontime=measure('on_time','已交付任务按期率','rd_task',2,'actual_end','%',{'status':'已完成'},True,'actual_end');ontime.update(aggregation='onTimeRate',secondField='plan_end',formulaNote='实际完成日不晚于计划日的已验收任务 ÷ 日期齐全的已验收任务。')
    def pending(id,label,unit,note):return dict(id=id,label=label,domain='research',sourceType='pending',sourceId='',schemaVersion=0,aggregation='sum',valueField='',unit=unit,precision=2,timeMode='period',formulaNote=note,description='推荐的管理指标口径，不是统一行业评分标准。当前缺少完整的匹配明细或观察结果，暂不计算；不能以未结项、缺失数据充当零或失败。')
    new.insert(2,widget('rd_ceo_efficiency','kpi','交付效率、转化与研发回报',12,2,analysis=dict(metrics=[speed,ontime,pending('win_rate','已决项目采用率','%','已采用项目 ÷（已采用 ＋ 明确未采用）×100%；排除仍在验证。'),pending('first_pass','首次验收通过率','%','第一次提交即通过的任务 ÷ 已完成首次验收的任务。'),pending('labor_yield','难度折算人效（公司口径）','分/h','同批验收任务的确认积分 ÷ 归属实际累计确认工时。'),pending('rd_return','研发投入回报（管理口径）','%','（归属销售毛利 − 研发投入）÷ 研发投入 ×100%；按项目累计。')])))
    replaced={x['id'] for x in new}
    c['widgets']=[w for w in c['widgets'] if w['id'] not in replaced]+new
    assert len(c['widgets'])==48 and len(c['pages'])==7
    return c
def main():
    c=configuration();path=ROOT/'configurations/research/ceo-research-20261110.json';path.write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared',path);return
    s=login('admin')
    def req(method,path,body=None):
        r=call(s,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(r.status_code,r.text[:600]);return r.json()
    path='/admin/portals/'+BEFORE['id'];live=req('GET',path)
    if RECEIPT.exists():
        receipt=json.loads(RECEIPT.read_text('utf-8'))
        if receipt.get('published') and live['publishedVersion']==receipt['published']['publishedVersion']:
            if {w['id'] for w in live['configuration']['widgets']}=={w['id'] for w in c['widgets']}:print('Already installed');return
            assert live==receipt['published'],'Portal changed after previous publication'
            receipt.setdefault('previous',[]).append(receipt['published'])
            saved=req('PUT',path,dict(version=live['version'],configuration=c));receipt['saved']=saved
            RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
        elif receipt.get('published'):
            # Merge only this task's widgets; preserve concurrent navigation/other-page edits.
            def normalized(value):
                if isinstance(value,list):return [normalized(x) for x in value]
                if isinstance(value,dict):return {k:normalized(v) for k,v in value.items() if not(k=='formulaNote' and v=='')}
                return value
            previous={w['id']:w for w in receipt['published']['configuration']['widgets'] if w.get('pageId')=='research'}
            current={w['id']:w for w in live['configuration']['widgets']}
            assert all(normalized(current.get(k))==normalized(v) for k,v in previous.items()),'R&D widgets changed concurrently; preserve current edits'
            receipt.setdefault('concurrentSnapshots',[]).append(live)
            c=configuration(live['configuration']);path_file=ROOT/'configurations/research/ceo-research-20261110.json'
            path_file.write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
            saved=req('PUT',path,dict(version=live['version'],configuration=c));receipt['saved']=saved
            RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
        else:
            saved=receipt['saved'];assert live['version']==saved['version'],'Portal changed since saved draft'
    else:
        assert live['version']==BEFORE['version'] and live['configuration']==BEFORE['configuration'],'CEO portal changed; preserve current edits'
        saved=req('PUT',path,dict(version=live['version'],configuration=c));receipt={'saved':saved};RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    receipt['published']=req('POST',path+'/publish',{'version':saved['version']});RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    print('CEO research tab published V'+str(receipt['published']['publishedVersion']))
if __name__=='__main__':main()
