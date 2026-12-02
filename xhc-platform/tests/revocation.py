"""Verify request-time revocation using the isolated development database."""
import json,subprocess,os,sys
from pathlib import Path
from smoke import login,call,check,checks,credentials
ROOT=Path(__file__).resolve().parents[1]
tools=json.loads((ROOT/'.local/tools.json').read_text(encoding='utf-8'))
def sql(query):
    e=os.environ.copy();e['PGPASSWORD']=credentials['databaseApp']
    subprocess.run([str(Path(tools['postgres'])/'psql.exe'),'-h','127.0.0.1','-p','15432','-U','xhc_app','-d','xhc_enterprise','-v','ON_ERROR_STOP=1','-c',query],env=e,check=True,capture_output=True)
admin=login('admin');employee=login('employee')
try:
    sql("UPDATE app_user SET enabled=false WHERE username='employee'")
    check('Account disable revokes existing session',call(employee,'GET','/api/workflow/requests').status_code==401)
finally:sql("UPDATE app_user SET enabled=true WHERE username='employee'")
from audit import sql as fixture_sql
from access_fixtures import revoked_role_permission
with revoked_role_permission(fixture_sql,'ADMIN','org:write'):
    check('Permission revoke applies without re-login',call(admin,'POST','/api/admin/org',json={'name':'must-not-be-created','parentId':'company'}).status_code==403)
(ROOT/'docs/verification/revocation.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
