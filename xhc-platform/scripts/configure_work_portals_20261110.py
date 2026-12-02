"""Publish only the reviewed employee and research portal configurations, with optimistic checks."""
import json,sys
from copy import deepcopy as cp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110'
OUT=ROOT/'configurations/research/work-portals-20261110.json'

def build():
    research=json.loads((LOCAL/'research-before.json').read_text('utf-8'))
    employee=json.loads((LOCAL/'employee-before.json').read_text('utf-8'))
    c=cp(research['configuration']);old={w['id']:w for w in c['widgets']}
    c['gap']=16;c['dashboard']['enabled']=False
    c['banner'].update(title='项目有进展，任务有着落。',subtitle='从立项、研发到验证交付，先找到今天要推进的工作。',note='项目 · 任务 · 交付')
    c['pages']=[dict(id='main',title='研发工作台',scopeEnabled=False),dict(id='delivery',title='交付与复核',scopeEnabled=False)]
    quick=cp(old['rd_quick']);quick.update(mobileOrder=0,title='快捷操作',height=0)
    quick['menuIds']=['menu:custom:0ad36a1c43864afc9207d19fbf260605','menu:custom:af1d62ff3ecd40059e3aacd55a6f365d','menu:custom:76dddbf003d54399abc4da865061e617','menu:custom:17911b203c8947d28957d5367dc8f9f9','menu:custom:80a138120c7c447dbde504bd070ac550','menu:custom:b70a9f9de66a4acb8ccd2ca4acd4dba1','menu:custom:f9c2c530603341b6b3da79bd7633ef38','menu:custom:3b4a54ee8c144618931d339f64d6188b']
    quick['appearance'].update(caption='立项、任务、排期与交付',density='compact',mobileMenuLimit=8)
    quick['appearance']['menuIcons']={m:i for m,i in zip(quick['menuIds'],['form','chip','clipboardCheck','calendar','clock','folderOpen','shield','award'])}
    def records(id,title,model,view,span,fields,status='',due='',completed='',closed=None,overdue=False,page='main',caption='',icon='clipboardCheck'):
        return dict(id=id,type='records',title=title,pageId=page,sourceId=model,recordView=view,span=span,height=0,mobileVisible=True,desktopVisible=True,showHeader=True,menuIds=[],audience=[],appearance=dict(icon=icon,accent='#3567bd',emphasis='primary' if id=='rd_projects' else 'standard',caption=caption,density='compact'),recordDisplay=dict(fields=fields,statusField=status,dueField=due,completedField=completed,closedValues=closed or [],overdueOnly=overdue))
    work=cp(old['rd_work']);work.update(span=4,height=0,title='我的待办审批');work['appearance'].update(caption='需我处理的项目及日常审批',density='compact')
    c['widgets']=[quick,
      records('rd_projects','项目进展','rd_project','main',7,['customer','manager','priority'],'status','plan_end','actual_end',['项目完成'],caption='查看客户、负责人和计划交付日期',icon='chip'),
      records('rd_tasks','我的研发任务','rd_task','mine',5,['project','task_type'],'status','plan_end','actual_end',['已完成'],caption='只显示分配给当前账号的任务'),work,
      records('rd_overdue','延期提醒','rd_task','main',4,['project','assignee'],'status','plan_end','actual_end',['已完成'],True,caption='超过计划结束日且尚未完成',icon='bell'),
      records('rd_changes','变更与整改','rd_change','main',4,['project','owner'],'status','due_date','closed_on',['已关闭'],caption='需求变更、技术问题与整改进展',icon='shield'),
      records('rd_delivery','交付资料','rd_delivery','main',6,['project','deliverable_type','submitted_by'],page='delivery',caption='原理图、PCB、BOM与测试报告',icon='folderOpen'),
      records('rd_validation','客户验证跟进','rd_validation','main',6,['project','owner','result'],page='delivery',caption='客户反馈、验证结论与下一步',icon='users'),
      records('rd_scores','积分分配与复核','rd_score','main',6,['person','awarded_points','confirmed_on'],'status',page='delivery',caption='按现有权限查看，复核后生效',icon='award'),
      records('rd_hours','工时登记与确认','rd_hours','main',6,['person','work_date','hours'],'status',page='delivery',caption='按实际项目和任务记录投入',icon='clock')]
    for i,w in enumerate(c['widgets']):w['mobileOrder']=i
    e=cp(employee['configuration']);widgets={w['id']:w for w in e['widgets']}
    e['gap']=16;e['banner'].update(title='开始今天的工作。',subtitle='常用服务一键进入，待办、日程与公司消息集中查看。')
    e['widgets']=[widgets[k] for k in ['services','overview','mywork','schedule','announcements','learning']]
    for i,w in enumerate(e['widgets']):w['mobileOrder']=i;w['appearance']['density']='compact'
    widgets['services'].update(title='快捷操作');widgets['services']['appearance'].update(caption='日常办事，一步直达',mobileMenuLimit=8)
    widgets['mywork'].update(title='我的工作',height=300);widgets['schedule']['height']=300
    widgets['announcements']['height']=260;widgets['learning']['height']=260
    return {research['id']:c,employee['id']:e}

def main():
    configs=build();OUT.write_text(json.dumps(configs,ensure_ascii=False,indent=2),'utf-8')
    if '--apply' not in sys.argv:print('Prepared employee and research portal configurations');return
    a=login('admin');receipt_path=LOCAL/'work-portals-receipt.json'
    receipt=json.loads(receipt_path.read_text('utf-8')) if receipt_path.exists() else {}
    before=json.loads((LOCAL/'portals-before.json').read_text('utf-8'))
    def req(method,path,body=None):
        r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:500]);return r.json()
    def save():receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),'utf-8')
    for pid,c in configs.items():
        if receipt.get(pid,{}).get('published'):continue
        live=req('GET','/admin/portals/'+pid)
        expected=receipt.get(pid,{}).get('saved',before[pid]);assert live['version']==expected['version'] and live['configuration']==expected['configuration'],'Concurrent portal edit; preserve it'
        if pid not in receipt:
            saved=req('PUT','/admin/portals/'+pid,dict(version=live['version'],configuration=c));receipt[pid]=dict(saved=saved);save()
        out=req('POST','/admin/portals/'+pid+'/publish',dict(version=receipt[pid]['saved']['version']));receipt[pid]['published']=out;save();print(out['configuration']['name'],'published V'+str(out['publishedVersion']))
    for pid,old in before.items():
        if pid not in configs:assert req('GET','/admin/portals/'+pid)==old,'Unexpected unrelated portal change'
    print('Other portals, including CEO, unchanged')

if __name__=='__main__':main()
