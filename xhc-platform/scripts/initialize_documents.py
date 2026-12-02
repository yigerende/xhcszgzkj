"""Explicit one-time audited document taxonomy and genuine platform guide. Never runs at startup."""
import json,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from smoke import login,call
from audit import sql

def main():
 assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
 manifest=ROOT/'.local/document-initialization.json'
 state=json.loads(manifest.read_text('utf8')) if manifest.exists() else {'categories':{},'requestId':str(uuid.uuid4())}
 if state.get('complete'):print('Document initialization already completed; preserving all edits and deletions.');return
 a=login('admin')
 def persist():manifest.write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf8')
 def req(method,path,body=None):
  r=call(a,method,'/api'+path,**({'json':body} if body is not None else {}));assert r.status_code==200,(path,r.status_code);return r.json()
 persist()
 for n,name in enumerate(['公司制度','产品资料','技术研发','业务文件','操作手册']):
  if name in state['categories']:continue
  existing=req('GET','/documents/categories?q='+name)['items']
  category=next((x for x in existing if x['name']==name and not x['parent_id']),None)
  if category is None:category=req('POST','/admin/engine-categories/documents',dict(name=name,description='企业文档分类，可按公司实际需要调整',sortOrder=(n+1)*10,parentId=None))
  state['categories'][name]=category['id'];persist()
 if 'file' not in state:
  data=(ROOT/'docs/document-center-guide.txt').read_bytes()
  r=call(a,'POST','/api/documents/upload',files={'file':('文档中心使用指南.txt',data,'text/plain')});assert r.status_code==200
  state['file']=r.json()['id'];persist()
 if 'document' not in state:
  d=req('POST','/documents',dict(categoryId=state['categories']['操作手册'],title='文档中心使用指南',description='平台实际功能与日常使用说明；这是系统帮助文档，不是示例经营数据。',fileId=state['file'],tags=['使用指南','文档中心'],requestId=state['requestId'],note='初始使用说明'))
  state['document']=d['id'];persist()
 d=req('GET','/documents/'+state['document'])
 if not state.get('shared'):
  rule=lambda kind,id:dict(type=kind,id=id,minLevel=0,maxLevel=100,descendants=False)
  d=req('PUT','/documents/'+d['id']+'/scope',dict(version=d['version'],audience=[rule('ALL','*')],editors=[rule('USER','admin')],downloaders=[rule('ALL','*')]))
  state['shared']=True;persist()
 if not d['published_revision']:req('POST','/documents/'+d['id']+'/publish',dict(version=d['version']))
 state['complete']=True;persist();print('Five editable classifications and published platform guide ready; all changes audited.')
if __name__=='__main__':main()
