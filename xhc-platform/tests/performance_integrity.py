"""Read-only verification that live capacity traffic retained atomic business audit evidence."""
import json
from smoke import ROOT,check,checks
from audit import sql,literal

def main():
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    state=json.loads((ROOT/'.local/performance-state.json').read_text(encoding='utf-8'));mid=literal(state['model']);fid=literal(state['flow'])
    live="r.model_id="+mid+" AND r.data->>'title' LIKE 'CAPACITY LIVE %'"
    count=sql('SELECT count(*) FROM model_record r WHERE '+live)
    check('Live capacity writes exist',int(count)>100)
    check('Every live created record has exactly one committed create audit',sql("SELECT count(*) FROM model_record r LEFT JOIN (SELECT resource_id,count(*) n FROM audit_event WHERE stage='BUSINESS' AND action='record:create' GROUP BY resource_id) a ON a.resource_id=r.id::text WHERE "+live+" AND coalesce(a.n,0)<>1")=='0')
    check('Every live process start has exactly one committed start audit',sql("SELECT count(*) FROM workflow_run w JOIN model_record r ON r.id=w.record_id LEFT JOIN (SELECT resource_id,count(*) n FROM audit_event WHERE stage='BUSINESS' AND action='flow:start' GROUP BY resource_id) a ON a.resource_id=w.id::text WHERE "+live+" AND coalesce(a.n,0)<>1")=='0')
    check('Every actual approval decision has corresponding task audit',sql("SELECT count(*) FROM workflow_decision d JOIN workflow_run w ON w.id=d.run_id LEFT JOIN (SELECT resource_id,details->>'taskId' task,count(*) n FROM audit_event WHERE stage='BUSINESS' AND action='flow:approve' GROUP BY resource_id,details->>'taskId') a ON a.resource_id=d.run_id::text AND a.task=d.task_id WHERE w.workflow_id="+fid+" AND d.comment='CAPACITY LIVE approval' AND coalesce(a.n,0)<>1")=='0')
    check('No duplicate actual task decisions',sql("SELECT count(*) FROM (SELECT d.task_id FROM workflow_decision d JOIN workflow_run w ON w.id=d.run_id WHERE w.workflow_id="+fid+" AND d.comment='CAPACITY LIVE approval' GROUP BY d.task_id HAVING count(*)>1) x")=='0')
    check('Record and workflow statuses agree',sql('SELECT count(*) FROM workflow_run w JOIN model_record r ON r.id=w.record_id WHERE w.workflow_id='+fid+' AND w.status<>r.approval_status')=='0')
    check('No duplicate per-user request keys',sql('SELECT count(*) FROM (SELECT owner,request_key FROM model_record WHERE model_id='+mid+' GROUP BY owner,request_key HAVING count(*)>1) x')=='0')
    (ROOT/'docs/verification/performance/integrity.json').write_text(json.dumps({'checks':checks,'liveRecordsAcrossPilotsAndFullRun':int(count)},indent=2),encoding='utf-8')

if __name__=='__main__':main()
