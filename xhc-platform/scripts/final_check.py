import ast,json,subprocess,sys
from pathlib import Path
from dev import ROOT,credentials
sys.stdout.reconfigure(encoding='utf-8')
files=subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'],cwd=ROOT).decode('utf-8').split('\0')
secrets=list(credentials().values())
for file in files:
 if not file:continue
 path=ROOT/file
 if path.suffix=='.py':ast.parse(path.read_text(encoding='utf-8'),filename=file)
 if path.suffix.lower() in ['.md','.json','.xml','.sql','.yml','.yaml','.py','.ts','.vue','.css','.txt','.cmd']:
  content=path.read_text(encoding='utf-8')
  if any(secret in content for secret in secrets):raise RuntimeError('Local credential found outside ignored directory: '+file)
print('Project scripts parse; local credentials are absent from source files.',flush=True)
reports={}
for name in ['smoke','revocation','persistence']:
 data=json.loads((ROOT/f'docs/verification/{name}.json').read_text(encoding='utf-8'))
 assert all(row['passed'] for row in data)
 reports[name]=len(data)
browser=json.loads((ROOT/'docs/verification/browser.json').read_text(encoding='utf-8'))
assert not browser['errors']
reports['browser']=len(browser['checks'])
print(json.dumps(reports),flush=True)
