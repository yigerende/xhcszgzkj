"""Restore visible return metrics and rename the CEO entry through audited configuration APIs."""
import json,sys
from copy import deepcopy as cp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
PID='ffa1d6fc-8f91-4aa1-a165-47483d07f2c7'
LOCAL=ROOT/'.local/research-optimization-20261110'
RECEIPT=LOCAL/'ceo-return-receipt.json'

def build(configuration):
    c=cp(configuration);c['name']='CEO驾驶舱'
    original=next(w for w in c['widgets'] if w['id']=='research_overview')
    financial=next(w for w in c['widgets'] if w['id']=='research')
    template=next(m for m in financial['analysis']['metrics'] if m['id']=='rd_input')
    metrics=[]
    for id,label,unit,formula,description in [
        ('rd_output_input','投入产出比（毛利口径）','倍','项目累计销售毛利 ÷ 累计研发投入；1倍表示覆盖研发投入。','按相同项目范围、币种和累计截止日期核算。销售毛利为不含税净收入减对应销售成本；研发投入含归集人工及样品、测试等直接费用，已计销售成本不得重复计入。项目销售/成本及工资分摊尚未接通，暂不能计算；投入为零或缺失不显示零比值。'),
        ('rd_return','研发投资回报率（ROI）','%','（项目累计销售毛利 − 研发投入）÷ 研发投入 × 100%。','本指标是项目研发投入的管理口径，不是企业净利率，也不是行业统一强制标准。与投入产出比使用同一项目集合和累计核算口径，合计毛利和投入后相除，不平均项目比率。财务归集尚未接通；缺失值或零投入暂不计算。'),
        ('labor_yield','研发人效（难度折算）','分/h','同批验收任务确认积分 ÷ 该批任务累计确认工时。','按公司项目类型、功率段、协议、步骤的已确认积分制度核算。分子分母必须属于同一批已验收任务、同一人员范围，不能拿本期积分直接除本期全部工时。跨任务匹配汇总尚未接通，暂不能计算；积分不等于销售额或工资。')]:
        m=cp(template);m.update(id=id,label=label,unit=unit,formulaNote=formula,description=description,scopeNote='需完成同批项目或任务的归属与累计核算，不能用公司总额替代个人结果。')
        metrics.append(m)
    w=cp(original);w.update(id='rd_ceo_return',title='研发投入产出',height=0,span=12,mobileOrder=0)
    w['appearance'].update(icon='growth',emphasis='primary',caption='看每1元研发投入带来的毛利，以及每小时完成的难度折算产出。')
    w['analysis'].update(metrics=metrics,kpiLayout='cards')
    original['appearance']['emphasis']='standard'
    research=[x for x in c['widgets'] if x['pageId']=='research' and x['id']!='rd_ceo_return']
    for i,x in enumerate(research,1):x['mobileOrder']=i
    c['widgets']=[x for x in c['widgets'] if x['pageId']!='research']+[w]+research
    # Remove an obsolete demo claim without changing the financial source or its security.
    financial['analysis']['metrics'][0]['description']='财务管理 → 经营损益核对；按会计期间合计已复核数据，CNY、不含税。财务报表研发费用尚未分摊到项目。'
    return c

def main():
    a=login('admin')
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:400]);return r.json()
    receipt=json.loads(RECEIPT.read_text('utf-8')) if RECEIPT.exists() else {}
    def save():RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    live=req('GET','/admin/portals/'+PID)
    if 'before' not in receipt:receipt['before']=live;save()
    if not receipt.get('published'):
        if not receipt.get('saved'):
            assert live['version']==receipt['before']['version'],'Concurrent portal edit'
            c=build(live['configuration'])
            (ROOT/'configurations/research/ceo-return-presentation-20261110.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
            receipt['saved']=req('PUT','/admin/portals/'+PID,dict(version=live['version'],configuration=c));save()
        else:assert live['version']==receipt['saved']['version'],'Concurrent edit after save'
        receipt['published']=req('POST','/admin/portals/'+PID+'/publish',dict(version=receipt['saved']['version']));save()
    receipt.setdefault('menus',{})
    menus=req('GET','/admin/menus')
    for m in menus:
        if m.get('pageKey')!='portal:'+PID or m['name']=='CEO驾驶舱':continue
        old=req('GET','/admin/menus/'+m['id'])
        body={k:old.get(k) for k in ['name','kind','parentId','pageKey','icon','sortOrder','enabled','minLevel','description','version','linkUrl','displayArea']};body['name']='CEO驾驶舱'
        receipt['menus'][m['id']]={'before':old};save()
        receipt['menus'][m['id']]['saved']=req('PUT','/admin/menus/'+m['id'],body);save()
    print('Published CEO return metrics V'+str(receipt['published']['publishedVersion'])+'; renamed matching menu entries.')
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
