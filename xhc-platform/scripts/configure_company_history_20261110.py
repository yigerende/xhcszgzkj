"""Record the user's supplied company history in the existing configurable timeline."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
LOCAL=ROOT/'.local/flow-density-research-20261110'
PID='3efd873f-ec36-48b8-aee7-908d0c9b0fdf'
MILESTONES=[
 dict(date='2023',title='战略合作',description='与华源、芯潭微达成战略合作'),
 dict(date='2022',title='成立浙江芯车新能源技术有限公司',description=''),
 dict(date='2021',title='公司与区域布局拓展',description='成立广东芯美利（东莞）\n成立芯华超广州、潮州分公司'),
 dict(date='2020',title='成立芯华超汕头、中山分公司',description=''),
 dict(date='2018',title='战略合作',description='与晶源微、富满、德普建立战略合作'),
 dict(date='2016',title='成立中稀源实业（深圳）有限公司',description=''),
 dict(date='2014',title='战略合作',description='与东科、士兰微建立战略合作'),
 dict(date='2012',title='公司成立',description='')
]
def main():
 receipt=LOCAL/'company-history-receipt.json'
 if receipt.exists():print('Company history already published; preserve later edits');return
 a=login('admin')
 def req(m,p,b=None):
  r=call(a,m,'/api'+p,**({'json':b} if b is not None else {}));assert r.status_code==200,(p,r.status_code);return r.json()
 before=req('GET','/admin/portals/'+PID);c=before['configuration']
 w=next(w for w in c['widgets'] if w['type']=='timeline');assert not w.get('milestones'),'Existing history found; review before changing'
 (LOCAL/'company-history-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),'utf-8')
 w['milestones']=MILESTONES
 p=req('PUT','/admin/portals/'+PID,dict(version=before['version'],configuration=c))
 p=req('POST','/admin/portals/'+PID+'/publish',dict(version=p['version']))
 receipt.write_text(json.dumps(p,ensure_ascii=False,indent=2),'utf-8')
 (ROOT/'configurations/company-content-20261110.json').write_text(json.dumps(p['configuration'],ensure_ascii=False,indent=2),'utf-8')
 (ROOT/'configurations/company-history-20261110.json').write_text(json.dumps(dict(source='User-provided company timeline screenshot, 2026-11-10',milestones=MILESTONES),ensure_ascii=False,indent=2),'utf-8')
 print('Published company history V'+str(p['publishedVersion'])+'; 8 milestones')
if __name__=='__main__':main()
