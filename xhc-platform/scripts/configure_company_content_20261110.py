"""Company information portal; actual news, pictures and milestones remain empty."""
import json,sys
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110';PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
def main():
 a=login('admin')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code,r.text[:350]);return r.json()
 snapshot=LOCAL/'company-content-before.json'
 if not snapshot.exists():snapshot.write_text(json.dumps(req('GET','/admin/portals/'+PID),ensure_ascii=False,indent=2),'utf-8')
 before=json.loads(snapshot.read_text('utf-8'));c=deepcopy(before['configuration']);w={x['id']:x for x in c['widgets']}
 categories=req('GET','/admin/notice-categories?pageSize=1000')['items'];ids={}
 for title in ['公司公告','公司新闻']:
  item=next((x for x in categories if x['name']==title),None)
  if not item:item=req('POST','/admin/notice-categories',dict(name=title))
  ids[title]=item['id']
 c['banner'].update(visible=False,showGreeting=False,title='公司门户',subtitle='')
 c['mobileLayout']='standard';c['gap']=18
 w['services']['appearance']['caption']='连接工作与服务';w['services']['span']=12
 w['announcements'].update(span=4,height=318,sourceId=ids['公司公告']);w['announcements']['appearance'].update(caption='重要通知 · 制度发布',emphasis='standard')
 news=deepcopy(w['announcements']);news.update(id='company_news',title='公司新闻',sourceId=ids['公司新闻'],span=7,height=280);news['appearance'].update(caption='公司动态 · 团队风采',icon='file')
 w['mywork'].update(span=5,height=280)
 w['schedule'].update(span=4,height=270)
 w['learning'].update(span=12,height=220)
 carousel=dict(id='company_hero',type='carousel',title='企业影像',span=8,height=318,slides=[],autoplay=True,interval=7,showHeader=False,pageId='main',audience=[])
 timeline=dict(id='company_journey',type='timeline',title='发展历程',span=8,height=270,milestones=[],pageId='main',audience=[])
 c['widgets']=[w['services'],carousel,w['announcements'],news,w['mywork'],timeline,w['schedule'],w['learning']]
 for i,x in enumerate(c['widgets']):x['mobileVisible']=True;x['desktopVisible']=True;x['mobileOrder']=i
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),'utf-8')
 receipt=LOCAL/'company-content-receipt.json'
 if receipt.exists():print('Already published');return
 current=req('GET','/admin/portals/'+PID);assert current['version']==before['version'] and current['configuration']==before['configuration'],'Concurrent edit; preserve it'
 current=req('PUT','/admin/portals/'+PID,dict(version=current['version'],configuration=c));result=req('POST','/admin/portals/'+PID+'/publish',dict(version=current['version']))
 receipt.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print('Company information portal published V'+str(result['publishedVersion']))
if __name__=='__main__':main()
