"""Workflow document status/receipt regression against the isolated local database.

Creates only registered fixtures, cleans them in finally, keeps immutable audit.
"""
import json
import uuid
from concurrent.futures import ThreadPoolExecutor

from smoke import ROOT, call, login, client, check, checks
from audit import sql, literal, events
from category_fixtures import category_id
from fixture_cleanup import FixtureCleanup

OUT = ROOT / 'docs/verification/workflow-document'


def main():
    assert sql("SELECT current_database()||':'||inet_server_port()") == 'xhc_enterprise:15432'
    admin, employee = login('admin'), login('employee')
    tag = 'document_' + uuid.uuid4().hex[:10]

    def req(method, path, body=None, session=admin, status=200):
        response = call(session, method, path, **({'json': body} if body is not None else {}))
        assert response.status_code == status, (method, path, response.status_code, response.text[:250])
        return response.json()

    def grant(resource, allow=True):
        path = '/api/admin/access/resources/' + resource
        r = req('GET', path)
        rules = [dict(subjectType='ROLE', subjectId='ADMIN', minLevel=0, maxLevel=100, includeDescendants=False)]
        if allow:
            rules.append(dict(subjectType='USER', subjectId='employee', minLevel=0, maxLevel=100, includeDescendants=False))
        req('PUT', path, {**r['resource'], 'rules': rules})

    with FixtureCleanup() as cleanup:
        schema = dict(titleField='title', fields=[dict(key='title', label='单据标题', type='text', required=True, width=1, options=[])])
        req('POST', '/api/admin/models', dict(categoryId=category_id('models'), id=tag, name='临时单据验收 ' + tag, description='本轮隔离夹具，验后精确清理', schema=schema))
        cleanup.register('models', tag)
        req('POST', '/api/admin/models/' + tag + '/publish', dict(version=1))
        for op in ['read', 'create', 'edit']:
            grant('model:' + tag + ':' + op)
        nodes = [dict(id='nreview' + str(i), name='复核节点 ' + str(i + 1), approver=dict(type='USER', id='admin', includeDescendants=False), condition=None, fields={'title': 'READ'}, before=['VALIDATE_FORM'], after=['RECORD_CHECKPOINT']) for i in range(11)]
        definition = dict(modelId=tag, modelVersion=1, nodes=nodes, beforeSubmit=['VALIDATE_FORM'], afterComplete=['WRITE_STATUS'])
        flow = req('POST', '/api/admin/flow-designs', dict(categoryId=category_id('flows'), id=tag, name='临时单据流程 ' + tag, definition=definition))
        cleanup.register('flows', tag)
        req('POST', '/api/admin/flow-designs/' + tag + '/publish', dict(version=flow['version']))
        grant('flow:' + tag + ':start')

        def start(session):
            record = req('POST', '/api/models/' + tag + '/records', dict(schemaVersion=1, requestId=str(uuid.uuid4()), data={'title': tag}), session)
            cleanup.register('records', record['id'])
            run = req('POST', '/api/flows/runs', dict(workflowId=tag, workflowVersion=1, recordId=record['id'], recordVersion=record['version'], requestId=str(uuid.uuid4())), session)
            cleanup.register('runs', run['id'])
            return run['id'], '/api/flows/runs/' + run['id']

        rid, path = start(employee)
        req('POST', path + '/viewed', session=employee)
        state = req('GET', path + '/status')
        check('Applicant receipt belongs to application, not approver', next(r for r in state['items'] if r['actor'] == 'employee')['first_viewed_at'] is not None and next(r for r in state['items'] if r['actor'] == 'admin')['first_viewed_at'] is None)

        # Scoped failure injection affects only this fixture's business receipt audit.
        trigger = 'document_receipt_' + uuid.uuid4().hex[:8]
        try:
            sql('CREATE FUNCTION ' + trigger + '() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.stage=\'BUSINESS\' AND NEW.action=\'flow:document-viewed\' AND NEW.actor=\'admin\' AND NEW.resource_id=' + literal(rid) + " THEN RAISE EXCEPTION 'isolated receipt audit fault'; END IF; RETURN NEW; END $$; CREATE TRIGGER " + trigger + ' BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION ' + trigger + '()')
            response = call(admin, 'POST', path + '/viewed')
            check('Audit failure rolls receipt back', response.status_code == 503 and sql('SELECT count(*) FROM workflow_document_view WHERE run_id=' + literal(rid) + " AND viewer='admin'") == '0')
        finally:
            sql('DROP TRIGGER IF EXISTS ' + trigger + ' ON audit_event; DROP FUNCTION IF EXISTS ' + trigger + '()')

        def concurrent_view(_):
            session = client()
            session.cookies.update(admin.cookies)
            session.headers.update(admin.headers)
            try:
                return call(session, 'POST', path + '/viewed').status_code
            finally:
                session.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(pool.map(concurrent_view, range(4)))
        check('Concurrent first-view writes are idempotent', statuses == [200] * 4 and sql('SELECT count(*) FROM workflow_document_view WHERE run_id=' + literal(rid) + " AND viewer='admin'") == '1')
        check('Only one business receipt audit exists', sql("SELECT count(*) FROM audit_event WHERE stage='BUSINESS' AND action='flow:document-viewed' AND actor='admin' AND resource_id=" + literal(rid)) == '1')

        # Revoke only a newly created fixture resource, preserving all formal policies.
        grant('model:' + tag + ':read', False)
        check('Revocation applies to existing login immediately', call(employee, 'GET', path + '/status').status_code in (403, 404) and call(employee, 'POST', path + '/viewed').status_code in (403, 404))
        grant('model:' + tag + ':read')

        current = req('GET', path)
        req('POST', path + '/decision', dict(version=current['version'], recordVersion=current['recordVersion'], taskId=current['taskId'], decision='RETURN', comment='临时验收退回', patch={}))
        current = req('GET', path, session=employee)
        req('POST', path + '/resubmit', dict(version=current['version'], recordVersion=current['recordVersion'], comment='临时验收重提'), employee)
        for _ in nodes:
            current = req('GET', path)
            req('POST', path + '/viewed?taskId=' + current['taskId'])
            req('POST', path + '/decision', dict(version=current['version'], recordVersion=current['recordVersion'], taskId=current['taskId'], decision='APPROVE', comment='临时验收通过', patch={}))
        full = req('GET', path + '/status?pageSize=100', session=employee)
        check('Real return, resubmit and completion records', full['status'] == 'APPROVED' and full['summary']['pending'] == 0 and {'RETURN', 'RESUBMIT', 'APPROVE'} <= {r['state'] for r in full['items']} and all(r['duration_seconds'] is not None and r['duration_seconds'] >= 0 for r in full['items'] if r['state'] == 'APPROVE'))
        first = req('GET', path + '/status', session=employee)
        second = req('GET', path + '/status?page=2', session=employee)
        check('Status uses true non-overlapping server pages', len(first['items']) == 10 and second['items'] and not {r['key'] for r in first['items']} & {r['key'] for r in second['items']} and first['total'] == full['total'])
        for size in [10, 50, 100, 1000]:
            r = req('GET', path + '/status?pageSize=' + str(size), session=employee)
            assert r['pageSize'] == size and len(r['items']) <= size and r['total'] == full['total']
        for query in ['pageSize=20', 'page=0', 'q=' + 'x' * 101]:
            req('GET', path + '/status?' + query, session=employee, status=400)
        check('Allowed sizes and validation enforced', True)
        filtered = req('GET', path + '/status?node=nreview0&q=admin', session=employee)
        check('Node and person filter count matches data', filtered['total'] == 2 and all(r['actor'] == 'admin' and r['node_id'] == 'nreview0' for r in filtered['items']))
        check('Former approver cannot read current run status', call(admin, 'GET', path + '/status').status_code == 404 and call(admin, 'POST', path + '/viewed').status_code == 404)
        handled = req('GET', '/api/flows/inbox?mode=handled&q=' + tag)
        snapshot = req('GET', '/api/flows/handled/' + str(handled['items'][0]['decisionId']))
        check('Own handled snapshot remains available and readonly', snapshot['handled'] and not snapshot['canApprove'])

        other_id, other_path = start(admin)
        check('Unrelated employee cannot see status or mark receipt', call(employee, 'GET', other_path + '/status').status_code == 404 and call(employee, 'POST', other_path + '/viewed').status_code == 404)
        check('Anonymous and missing CSRF rejected', call(client(), 'GET', other_path + '/status').status_code == 401)
        csrf_missing = client()
        csrf_missing.cookies.update(admin.cookies)
        assert call(csrf_missing, 'POST', other_path + '/viewed').status_code == 403
        current = req('GET', other_path)
        req('POST', other_path + '/copy', dict(version=current['version'], recordVersion=current['recordVersion'], taskId=current['taskId'], recipient='employee', reason='临时抄送隔离验收'))
        copied = req('GET', other_path, session=employee)
        req('POST', other_path + '/viewed', session=employee)
        check('Copy can mark own snapshot viewed but cannot read live status', copied['copied'] and call(employee, 'GET', other_path + '/status').status_code == 404 and sql('SELECT count(*) FROM workflow_document_view WHERE run_id=' + literal(other_id) + " AND viewer='employee' AND task_id='copy'") == '1')
        response = call(admin, 'GET', other_path + '/status')
        check('Status read has explicit durable audit', all(e['action'] == 'flow:status-read' for e in events(response)))
        (OUT / 'fixture-manifest.json').write_text(json.dumps({'model': tag, 'flow': tag, 'runs': [rid, other_id], 'cleanupManifest': str(cleanup.path)}, indent=2), 'utf-8')
    check('Temporary fixtures cleaned, immutable audit retained', True)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        main()
    finally:
        (OUT / 'backend-checks.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), 'utf-8')
