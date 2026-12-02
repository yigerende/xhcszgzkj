"""Company landing page, installed through versioned, audited portal/menu APIs."""
import json,sys
from pathlib import Path
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110'
PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
def main():
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:300]);return r.json()
 snapshot=LOCAL/'company-before.json'
 if not snapshot.exists():snapshot.write_text(json.dumps(req('GET','/admin/portals/'+PID),ensure_ascii=False,indent=2),'utf-8')
 before=json.loads(snapshot.read_text('utf-8'));c=deepcopy(before['configuration']);w={x['id']:x for x in c['widgets']}
 c.update(name='公司门户',isDefault=True,autoAssign=True,priority=0)
 c['navigation'].update(description='公司公告、公共服务与个人工作入口')
 c['banner'].update(title='芯华超 · 连接每一份协作',subtitle='面向客户需求，连接销售、研发、供应链与职能服务。',note='电源方案 · 企业协作',eyebrow='XINHUACHAO · COMPANY WORKPLACE')
 c['widgets']=[w[k] for k in ['services','overview','announcements','mywork','schedule','learning']]
 w['announcements'].update(title='公司公告',span=7,height=300);w['announcements']['appearance'].update(caption='公司动态、制度通知与重要事项',emphasis='primary')
 w['mywork'].update(title='我的待办与申请',span=5,height=300);w['mywork']['appearance'].update(caption='需要我处理的事项与申请进展',emphasis='standard')
 w['schedule'].update(span=7,height=280);w['learning'].update(span=5,height=280)
 for i,item in enumerate(c['widgets']):item['mobileOrder']=i
 (ROOT/'configurations/company-portal-20261110.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
 if '--apply' not in sys.argv:print('Company configuration prepared');return
 receipt=LOCAL/'company-portal-receipt.json';saved=json.loads(receipt.read_text('utf-8')) if receipt.exists() else {}
 if not saved.get('portal'):
  current=req('GET','/admin/portals/'+PID);assert current['version']==before['version'] and current['configuration']==before['configuration'],'Concurrent edit; preserve it'
  current=req('PUT','/admin/portals/'+PID,dict(version=current['version'],configuration=c));saved['portal']=req('POST','/admin/portals/'+PID+'/publish',dict(version=current['version']));receipt.write_text(json.dumps(saved,ensure_ascii=False,indent=2),'utf-8')
 if not saved.get('menu'):
  m=next(m for m in req('GET','/admin/menus') if m['pageKey']=='home');saved['menuBefore']=m
  saved['menu']=req('PUT','/admin/menus/'+m['id'],{**m,'name':'公司门户','description':'所有员工统一进入的公司首页'})
  receipt.write_text(json.dumps(saved,ensure_ascii=False,indent=2),'utf-8')
 print('Company portal published V'+str(saved['portal']['publishedVersion'])+'; home menu renamed')
if __name__=='__main__':main()
