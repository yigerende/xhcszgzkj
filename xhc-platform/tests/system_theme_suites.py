"""Global appearance contract; restore the existing suite without touching business data."""
import json
from smoke import ROOT,login,call,check,checks,client
from fixture_cleanup import rows
from research_test_identity import employee_identity
OUT=ROOT/'docs/verification/system-theme-suites-20261117'
def req(a,method,path,data=None,status=200):
 r=call(a,method,'/api'+path,json=data) if data is not None else call(a,method,'/api'+path)
 assert r.status_code==status,(method,path,r.status_code,r.text[:240]);return r.json() if r.content else None
def stripped(b):return {k:v for k,v in b.items() if k not in ('version','systemThemeSuite')}
def main():
 OUT.mkdir(parents=True,exist_ok=True);a=login('admin');before=req(a,'GET','/admin/branding');original=before.get('systemThemeSuite','current');saved=None
 portals=rows('SELECT id,version,published_version FROM portal_template ORDER BY id')
 try:
  conf=req(a,'GET','/admin/system-theme');check('Global suite and public branding agree',conf['suite']==original and conf['version']==before['version'])
  req(a,'PUT','/admin/system-theme',dict(version=conf['version'],suite='https://external.invalid/theme.css'),status=400);check('Only local registered suites accepted',True)
  saved=req(a,'PUT','/admin/system-theme',dict(version=conf['version'],suite='clarity'));check('Global suite persists',saved['systemThemeSuite']=='clarity')
  check('Brand names, uploaded logos and motion settings preserved',stripped(saved)==stripped(before))
  check('All clients receive same public setting',req(client(),'GET','/branding')['systemThemeSuite']=='clarity')
  req(a,'PUT','/admin/system-theme',dict(version=conf['version'],suite='current'),status=409);check('Stale configuration update rejected',True)
  keys=['assistantName','assistantMark','assistantTheme','assistantMotion','faviconMark','faviconTheme']
  saved=req(a,'PUT','/admin/branding',dict(version=saved['version'],settings={k:before[k] for k in keys}))
  check('Independent branding save preserves system theme',saved['systemThemeSuite']=='clarity' and stripped(saved)==stripped(before))
  with employee_identity(a) as (_,employee):
   req(employee,'GET','/admin/system-theme',status=403)
   req(employee,'PUT','/admin/system-theme',dict(version=saved['version'],suite='current'),status=403)
   check('Unauthorized employee cannot administer theme',True)
  raw=client();raw.cookies.update(a.cookies)
  req(raw,'PUT','/admin/system-theme',dict(version=saved['version'],suite='current'),status=403);check('CSRF required',True)
  check('No portal draft or publication changed',rows('SELECT id,version,published_version FROM portal_template ORDER BY id')==portals)
 finally:
  if saved:
   now=req(a,'GET','/admin/system-theme')
   # Avoid reverting a concurrent user's choice or unrelated branding changes.
   assert now['version']==saved['version'],'Concurrent configuration change; do not overwrite it'
   restored=req(a,'PUT','/admin/system-theme',dict(version=now['version'],suite=original))
   check('Original suite restored',restored['systemThemeSuite']==original)
   check('Only suite/revision modified',stripped(restored)==stripped(before))
   check('Theme revisions retained',bool(rows("SELECT version FROM platform_branding_revision WHERE version="+str(restored['version']))))
 (OUT/'api-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
 print('PASS Global theme checks; original suite restored')
if __name__=='__main__':main()
