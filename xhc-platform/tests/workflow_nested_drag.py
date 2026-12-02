"""Local real-pointer nested menu check; only creates and removes owned fixtures."""
import json,uuid
from workflow_center_browser import batch,evaluate
from smoke import ROOT,login,call

def main():
 admin=login('admin');ids=[];checks=[]
 def create(name,parent):
  r=call(admin,'POST','/api/admin/menus',json=dict(name=name,kind='SIDE_MENU' if parent else 'TOP_MENU',parentId=parent,pageKey='workspace',icon='grid',sortOrder=0,enabled=True,minLevel=0,description='V23 拖动临时验收'));assert r.status_code==200,r.text;id=r.json()['id'];ids.append(id);return id
 try:
  tag='拖动验证'+uuid.uuid4().hex[:5];top=create(tag+'根',None);one=create(tag+'子一',top);two=create(tag+'子二',top)
  source='[data-menu-id="'+two+'"] button';target='tr:has([data-menu-id="'+one+'"])'
  batch(['set','viewport','1366','768'],['open','http://127.0.0.1:15174/navigation'],['wait',source],['wait','--fn','!document.querySelector('+json.dumps(source)+').disabled'],['scrollintoview',target])
  p=evaluate('(()=>{const a=document.querySelector('+json.dumps(source)+').getBoundingClientRect(),b=document.querySelector('+json.dumps(target)+').getBoundingClientRect();return {x:a.x+a.width/2,y:a.y+a.height/2,tx:b.x+200,ty:b.y+b.height/2}})()')
  commands=[['mouse','move',str(round(p['x'])),str(round(p['y']))],['mouse','down']]
  for i in range(1,9):commands.append(['mouse','move',str(round(p['x']+(p['tx']-p['x'])*i/8)),str(round(p['y']+(p['ty']-p['y'])*i/8))])
  batch(*commands,['mouse','up'],['wait','--text','菜单位置已保存'])
  r=call(admin,'GET','/api/admin/menus/'+two).json();assert r['parentId']==one,r
  checks.append(dict(name='Real pointer drag nests a side menu under another side menu',passed=True));print('PASS nested pointer drag')
  batch(['screenshot',str(ROOT/'docs/verification/workflow-center/nested-drag.png')])
 finally:
  for id in reversed(ids):
   r=call(admin,'GET','/api/admin/menus/'+id).json();x=call(admin,'DELETE','/api/admin/menus/'+id,params={'version':r['version']});assert x.status_code==200,x.text
  (ROOT/'docs/verification/workflow-center/drag.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
