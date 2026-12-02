"""CEO R&D presentation follows technical delivery and customer adoption, all portal configuration."""
import json,sys
from copy import deepcopy as cp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/research-optimization-20261110'
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
BEFORE=LOCAL/'ceo-industry-design-before.json';RECEIPT=LOCAL/'ceo-industry-design-receipt.json'

def build(c):
    c=cp(c);ws={w['id']:w for w in c['widgets'] if w['pageId']=='research'}
    def style(id,title,span=6,height=320,caption='',icon='chart'):
        w=ws[id];w.update(title=title,span=span,height=height)
        w['appearance'].update(icon=icon,caption=caption,emphasis='standard');return w
    overview=ws['research_overview'];core={m['id']:m for m in overview['analysis']['metrics']}
    efficiency={m['id']:m for m in ws['rd_ceo_efficiency']['analysis']['metrics']}
    overview['analysis']['metrics']=[core['projects'],core['accepted'],core['hours'],efficiency['on_time'],efficiency['lead_days']]
    style('research_overview','研发经营概览',12,0,'技术交付 · 资源投入 · 客户导入','chip')
    overview['appearance']['emphasis']='primary'
    for m,note in zip(overview['analysis']['metrics'],['当前授权项目总数','当前已完成验收任务数','期间已确认工时之和','按期完成数 ÷ 有效交付数','有效任务执行自然日均值']):m['formulaNote']=note
    pipeline=style('rd_ceo_outcomes','客户导入与量产进展',12,0,'当前阶段分布；暂停和取消单独保留，不当作研发零贡献。','flow')
    pipeline['analysis'].update(chart='stages',stageOrder=['待验证','验证中','客户采用','小批试产','批量应用','暂停','客户取消'])
    pipeline['analysis']['metrics'][0]['formulaNote']='按项目当前客户采用阶段计数；不是累计转化漏斗。'
    style('rd_ceo_hours','人员投入',4,330,'已确认工时 · 按工时人员','users')
    style('rd_ceo_points','验收贡献',4,330,'已确认积分 · 公司难度制度','award')
    style('rd_ceo_tasks','任务交付状态',4,330,'待办、验收、返工与暂停','check')
    ws['rd_ceo_tasks']['analysis']['chart']='donut'
    risks=style('rd_ceo_efficiency','需要关注的任务',4,0,'当前队列，便于安排资源和处理阻塞。','bell')
    template=cp(core['pending']);riskmetrics=[]
    for id,label,state in [('unassigned','待分配任务','待分配'),('review','待验收任务','待验收'),('rework','需返工任务','需返工'),('paused','暂停任务','暂停')]:
        m=cp(template);m.update(id=id,label=label,filters=[dict(field='status',value=state)],formulaNote='任务状态为“'+state+'”的数量');riskmetrics.append(m)
    risks['analysis']['metrics']=riskmetrics;risks['analysis']['kpiLayout']='rows'
    style('rd_ceo_projects','项目跟进',8,420,'打开项目核对客户、负责人、排期与技术交付。','folder')
    style('rd_ceo_project_hours','项目投入分布',6,330,'按项目归集已确认工时，识别高投入项目。','clock')
    style('rd_ceo_work_kinds','投入性质与返工',6,330,'区分首次开发、复用、返工、客户变更与技术支持。','chart')
    ws['rd_ceo_work_kinds']['analysis']['chart']='donut'
    style('rd_ceo_customers','客户研发覆盖',6,340,'按关联客户统计项目数；不是客户利润排行。','building')
    style('research','项目收益核算',12,0,'项目收入、毛利与研发成本归集；未接通的金额不填零。','wallet')
    ws['research']['analysis']['kpiLayout']='rows'
    fin=ws['research']['analysis']['metrics']
    fin[0]['label']='报表研发费用';fin[0]['formulaNote']='已复核财务报表合计，未分摊到项目。'
    for m in fin[1:]:m['formulaNote']={'rd_sales':'可归属的不含税净销售收入','rd_gross':'项目净收入 − 对应销售成本','rd_margin':'项目销售毛利 ÷ 净收入 × 100%','rd_input':'归集人工＋样品测试等直接费用，避免重复','rd_contribution':'项目销售毛利 − 项目研发投入'}[m['id']]
    # Power range and protocol are distinct company product dimensions, not a made-up generic software project taxonomy.
    for id,field,title in [('research_tasks_mix','power','功率规格分布'),('research_projects_trend','protocol','协议分布')]:
        w=style(id,title,6,300,'按项目登记规格统计；同类方案之间比较投入与交付。','chip')
        m=cp(core['projects']);m.update(id=field,label='项目数',formulaNote='按项目登记的'+('功率规格原值' if field=='power' else '协议')+'分类计数。')
        w['type']='composition';w['analysis'].update(metrics=[m],dimension=field,chart='bar')
    style('rd_ceo_validation','客户验证与采用证据',6,300,'技术验收之后，继续追踪客户验证和采用。','file')
    style('rd_ceo_changes','变更与整改跟踪',12,300,'保留客户变更、内部返工和处理依据。','shield')
    basis=style('rd_ceo_basis','口径与行业依据',12,0,'','file')
    basis['blocks']=[dict(type='paragraph',text='电源方案代理商的研发/FAE工作围绕选型、方案设计、样机调试、测试验证和客户导入，持续服务量产。参考TI设计开发生命周期及大联大技术增值服务；公司流程允许按项目实际选择步骤。'),dict(type='paragraph',text='技术验收不等于客户采用，采用不等于收入或回款。积分是内部难度折算；人效须匹配同批验收任务和累计确认工时。项目收入、毛利和研发投入必须按同一项目归属，不重复计给每位工程师。'),dict(type='paragraph',text='首次验收通过率、采用率、同批积分工时人效和项目投入回报须补齐有效样本与财务归因后计算。当前阶段图展示当前状态分布，不宣称累计转化率。')]
    order=['research_overview','rd_ceo_outcomes','rd_ceo_hours','rd_ceo_points','rd_ceo_tasks','rd_ceo_projects','rd_ceo_efficiency','rd_ceo_project_hours','rd_ceo_work_kinds','rd_ceo_customers','research_tasks_mix','research_projects_trend','rd_ceo_validation','rd_ceo_changes','research','rd_ceo_basis']
    for i,id in enumerate(order):ws[id]['mobileOrder']=i
    c['widgets']=[w for w in c['widgets'] if w['pageId']!='research']+[ws[id] for id in order]
    return c

def main():
    a=login('admin')
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:400]);return r.json()
    live=req('GET','/admin/portals/'+PID)
    if not BEFORE.exists():BEFORE.write_text(json.dumps(live,ensure_ascii=False,indent=2),'utf-8')
    before=json.loads(BEFORE.read_text('utf-8'));c=build(before['configuration'])
    (ROOT/'configurations/research/ceo-industry-presentation-20261110.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared CEO R&D industry presentation');return
    receipt=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else dict(before=before)
    if receipt.get('published'):
        if '--refine' not in sys.argv:print('Already published');return
        assert live['version']==receipt['published']['version'],'Concurrent CEO edit before refinement'
        receipt=dict(before=before,previous=receipt)
        saved=req('PUT','/admin/portals/'+PID,dict(version=live['version'],configuration=c))
        receipt['saved']=saved;RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
        live=saved
    if receipt.get('saved'):
        saved=receipt['saved'];assert live['version']==saved['version'],'Concurrent CEO edit after save'
    else:
        assert live['version']==before['version'],'Concurrent CEO edit'
        saved=req('PUT','/admin/portals/'+PID,dict(version=live['version'],configuration=c))
        receipt['saved']=saved;RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    published=req('POST','/admin/portals/'+PID+'/publish',dict(version=saved['version']))
    receipt['published']=published;RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8');print('CEO V'+str(published['publishedVersion']))

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
