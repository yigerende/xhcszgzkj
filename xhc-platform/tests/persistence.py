"""Read-only persistence verification after a full local restart."""
import json,sys
from pathlib import Path
from smoke import login,call,check,checks
ROOT=Path(__file__).resolve().parents[1]
records=json.loads((ROOT/'.local/smoke-records.json').read_text(encoding='utf-8'))
admin=login('admin');employee=login('employee')
check('Organization survived restart',any(r['id']==records['organization'] for r in call(admin,'GET','/api/admin/org').json()))
check('Form revision survived restart',call(admin,'GET','/api/admin/forms/'+records['form']).json()['version']==2)
rows=call(employee,'GET','/api/workflow/requests').json()
check('Completed requests survived restart',all(any(r['id']==rid and r['status'] in ['APPROVED','REJECTED'] for r in rows) for rid in records['requests']))
check('Workflow definition not duplicated',len(call(admin,'GET','/api/admin/workflows').json())==1)
check('User bootstrap is idempotent',len(call(admin,'GET','/api/admin/users').json())==2)
(ROOT/'docs/verification/persistence.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
