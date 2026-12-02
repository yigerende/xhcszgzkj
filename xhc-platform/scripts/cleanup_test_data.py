"""Explicit, resumable local-fixture maintenance. Never accepts a remote database.

First produce/review an ID manifest; --apply operates only on that frozen manifest.
Flowable instances are finished through audited HTTP commands. SQL maintenance
uses the application's exclusive policy lock and writes append-only audit events.
No release, decision, form history or audit event is physically deleted.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from smoke import login, call, credentials

LOCAL = ROOT / '.local'
PLAN = LOCAL / 'test-cleanup-plan.json'
KEEP_MODELS = {'crm_approval', 'rd_request', 'rd_project', 'rd_task', 'rd_hours',
               'rd_delivery', 'rd_change', 'rd_attendance', 'rd_labor_cost', 'rd_revenue'}
KEEP_FLOWS = {'rd_initiation'}
KEEP_MODELS.update({'rd_score_rule', 'rd_score', 'rd_validation'})
# Explicit reviewed formal application manifests, not inference from current DB names.
for formal_manifest in [ROOT/'configurations/people-finance/manifest.json',ROOT/'configurations/supply-chain/manifest.json',ROOT/'configurations/marketing-collaboration/manifest.json',ROOT/'configurations/marketing-personal/manifest.json',ROOT/'configurations/directory/manifest.json',ROOT/'configurations/performance/manifest.json',ROOT/'configurations/oa-workflows/manifest.json',ROOT/'configurations/research/oa-alignment-20261110.json']:
    if formal_manifest.exists():
        formal=json.loads(formal_manifest.read_text('utf-8'))
        KEEP_MODELS.update(x['id'] for x in formal.get('models',[]))
        KEEP_FLOWS.update(x['id'] for x in formal.get('flows',[]))
LABEL = re.compile(r'验收|验证|回归|示例|test|TEST|CAPACITY|CONCURRENCY|STUDIO|LAYOUT|^CW-|^FLOW|^SMOKE-|^AUDIT-|^MOBILE-|^DIR[0-9a-f]')


def lit(v):
    return "'" + str(v).replace("'", "''") + "'"


def values(ids):
    return ','.join(lit(x) for x in ids) or "'00000000-0000-0000-0000-000000000000'"


def sql(statement):
    tools = json.loads((LOCAL / 'tools.json').read_text('utf-8'))
    env = os.environ.copy()
    env['PGPASSWORD'] = credentials['databaseApp']
    result = subprocess.run([str(Path(tools['postgres']) / 'psql.exe'),
                             '-X', '-h', '127.0.0.1', '-p', '15432', '-U', 'xhc_app',
                             '-d', 'xhc_enterprise', '-v', 'ON_ERROR_STOP=1', '-At', '-q'],
                            input=statement, env=env, capture_output=True, encoding='utf-8')
    if result.returncode:
        (LOCAL / 'test-cleanup-error.log').write_text(result.stderr, 'utf-8')
        raise RuntimeError('Local cleanup transaction failed; details in .local/test-cleanup-error.log')
    return result.stdout.strip()


def rows(query):
    return json.loads(sql("SELECT coalesce(json_agg(t),'[]') FROM (" + query + ') t;'))


def guard(condition, message):
    return 'DO $$ BEGIN IF ' + condition + ' THEN RAISE EXCEPTION ' + lit(message) + '; END IF; END $$;\n'


def event(plan, kind, ids, extra=None):
    details = dict(planId=plan['id'], targetIds=ids, count=len(ids), historyPreserved=True,
                   authorizedBy=plan.get('authorizedBy','user-request-2026-10-28'), **(extra or {}))
    return """INSERT INTO audit_event(actor,action,resource_id,category,module,summary,object_type,
      stage,outcome,trust,actor_type,source,request_id,details)
      VALUES ('system:fixture-cleanup','maintenance:cleanup',%s,'config','测试数据清理',
      '按明确清单清理测试数据并保留历史',%s,'SYSTEM','SUCCESS','server_confirmed','SYSTEM','system',%s,%s::jsonb);\n""" % (
        lit(plan['id']), lit(kind), lit(plan['id']), lit(json.dumps(details, ensure_ascii=False)))


def tx(body):
    return sql("BEGIN; SET LOCAL lock_timeout='10s'; SET LOCAL statement_timeout='90s';\n"
               "SELECT pg_advisory_xact_lock(82745109);\n" + body + '\nCOMMIT;')


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def prepare():
    if PLAN.exists():
        raise RuntimeError('A plan already exists; review or explicitly archive it before preparing another.')
    models = rows('SELECT id,name,version FROM business_model WHERE deleted_at IS NULL ORDER BY id')
    flows = rows('SELECT id,name,version FROM workflow_design WHERE deleted_at IS NULL ORDER BY id')
    target_models = [m for m in models if m['id'] not in KEEP_MODELS and (LABEL.search(m['name']) or re.fullmatch(r'(deeprelated|relmodel)_[0-9a-f]{8}',m['id']))]
    target_flows = [f for f in flows if f['id'] not in KEEP_FLOWS and
                    (LABEL.search(f['name']) or re.search(r'_[a-f0-9]{6,}$', f['id']))]
    unclassified = [m['id'] for m in models if m['id'] not in KEEP_MODELS and m not in target_models]
    unclassified += [f['id'] for f in flows if f['id'] not in KEEP_FLOWS and f not in target_flows]
    if unclassified:
        raise RuntimeError('Unclassified definitions require review: ' + ', '.join(unclassified))
    mids, fids = values(m['id'] for m in target_models), values(f['id'] for f in target_flows)
    records = rows(f"""SELECT r.id,r.model_id,r.version,r.archived FROM model_record r
      WHERE r.model_id IN ({mids}) OR r.id IN (SELECT record_id FROM workflow_run WHERE workflow_id IN ({fids}))
      OR (r.model_id IN ({values(KEEP_MODELS - {'crm_approval'})})
          AND (r.data->>'title' LIKE '研发验收-%' OR r.data->>'title' LIKE '研发容量验收-%')) ORDER BY r.id""")
    rids = values(r['id'] for r in records)
    runs = rows(f'SELECT id,workflow_id,status FROM workflow_run WHERE workflow_id IN ({fids}) OR record_id IN ({rids}) ORDER BY id')
    requests = [r for r in rows('SELECT id,title,status FROM business_request WHERE deleted_at IS NULL ORDER BY id')
                if LABEL.search(r['title'])]
    plan = dict(id=str(uuid.uuid4()), models=target_models, flows=target_flows, records=records,
                runs=runs, requests=requests, preservedModels=sorted(KEEP_MODELS), preservedFlows=sorted(KEEP_FLOWS))
    plan['fingerprint'] = fingerprint(plan)
    PLAN.write_text(json.dumps(plan, indent=2, ensure_ascii=False), 'utf-8')
    print('Prepared explicit plan:', summary(plan))


def summary(plan):
    return {k: len(plan[k]) for k in ('models', 'flows', 'records', 'runs', 'requests')}


def apply(plan_path=PLAN):
    plan = json.loads(plan_path.read_text('utf-8'))
    expected = plan.pop('fingerprint')
    if fingerprint(plan) != expected:
        raise RuntimeError('Plan changed after review')
    plan['fingerprint'] = expected
    assert not (KEEP_MODELS & {m['id'] for m in plan['models']})
    assert not (KEEP_FLOWS & {f['id'] for f in plan['flows']})
    mids, fids = values(m['id'] for m in plan['models']), values(f['id'] for f in plan['flows'])
    rids, runids, bids = (values(r['id'] for r in plan[k]) for k in ('records', 'runs', 'requests'))
    # Check for real records referencing fixtures before changing any state.
    linked = rows(f"""SELECT DISTINCT r.id,r.model_id FROM model_record_reference x
      JOIN model_record r ON r.id=x.record_id
      WHERE x.model_target IN ({rids}) AND r.id NOT IN ({rids}) AND NOT r.archived""")
    if linked:
        raise RuntimeError('Non-fixture records reference cleanup targets; review required')
    formal_defs = rows(f"SELECT id,schema AS definition FROM business_model WHERE id NOT IN ({mids}) AND deleted_at IS NULL")
    formal_defs += rows(f"SELECT id,definition FROM workflow_design WHERE id NOT IN ({fids}) AND deleted_at IS NULL")
    target_names = {m['id'] for m in plan['models']} | {f['id'] for f in plan['flows']}
    def strings(value):
        if isinstance(value, str): yield value
        elif isinstance(value, dict):
            for v in value.values(): yield from strings(v)
        elif isinstance(value, list):
            for v in value: yield from strings(v)
    if any(target_names & set(strings(d['definition'])) for d in formal_defs):
        raise RuntimeError('A retained definition references a cleanup target')
    backup = LOCAL / 'backups' / (plan['id'] + '.json.gz')
    if not backup.exists():
        backup.parent.mkdir(exist_ok=True)
        snapshot = dict(plan=plan)
        for table, where in [('business_model', f'id IN ({mids})'), ('workflow_design', f'id IN ({fids})'),
                             ('model_record', f'id IN ({rids})'), ('workflow_run', f'id IN ({runids})'),
                             ('business_request', f'id IN ({bids})'), ('inbox_message', f"id IN (SELECT id FROM notification_job WHERE (target_id IN ({runids}) AND target_type='FLOW' OR target_id IN ({rids}) AND target_type='MODEL'))"), ('access_resource', 'deleted_at IS NULL')]:
            snapshot[table] = rows(f'SELECT * FROM {table} WHERE {where}')
        with gzip.open(backup, 'wt', encoding='utf-8') as f: json.dump(snapshot, f, ensure_ascii=False)
    admin = login('admin')
    for run in rows(f"SELECT id FROM workflow_run WHERE id IN ({runids}) AND status IN ('PENDING','RETURNED')"):
        path = '/api/admin/flow-operations/monitor/' + run['id']
        response = call(admin, 'GET', path)
        if response.status_code != 200: raise RuntimeError('Cannot inspect test run: ' + run['id'])
        item = response.json()
        response = call(admin, 'POST', path + '/interventions', json=dict(action='TERMINATE',
            version=item['version'], recordVersion=item['recordVersion'], requestId=str(uuid.uuid4()),
            reason='按用户要求清理已完成验收的测试流程数据'))
        if response.status_code != 200: raise RuntimeError('Cannot terminate test run: ' + run['id'])
        print('Terminated test run', run['id'], flush=True)
    pending = {r['id'] for r in rows(f"SELECT id FROM business_request WHERE id IN ({bids}) AND status='PENDING'")}
    tasks = call(admin, 'GET', '/api/workflow/tasks')
    if tasks.status_code != 200: raise RuntimeError('Cannot inspect foundation tasks')
    for task in tasks.json():
        if task['id'] in pending:
            response = call(admin, 'POST', '/api/workflow/tasks/' + task['taskId'] + '/complete', json={'approved': False})
            if response.status_code != 200: raise RuntimeError('Cannot close labelled foundation test request')
    # Stop grants and queued sources first, under the same lock as all configuration writes.
    body = guard(f"EXISTS(SELECT 1 FROM workflow_run WHERE id IN ({runids}) AND status IN ('PENDING','RETURNED')) OR EXISTS(SELECT 1 FROM business_request WHERE id IN ({bids}) AND status='PENDING')", 'Active test instance remains')
    body += guard(f"EXISTS(SELECT 1 FROM model_record WHERE model_id IN ({mids}) AND id NOT IN ({rids}))", 'Fixture set changed; prepare another manifest')
    for table, key in [('business_model','models'), ('workflow_design','flows')]:
        for item in plan[key]:
            body += guard(f"EXISTS(SELECT 1 FROM {table} WHERE id={lit(item['id'])} AND deleted_at IS NULL AND (name<>{lit(item['name'])} OR version<>{item['version']}))", 'Definition changed after inventory')
    resource_condition = f"id IN (SELECT resource_id FROM model_scope_rule WHERE model_id IN ({mids})) OR id IN (SELECT read_resource FROM model_field_policy WHERE model_id IN ({mids}) UNION SELECT write_resource FROM model_field_policy WHERE model_id IN ({mids})) OR split_part(id,':',1)='model' AND split_part(id,':',2) IN ({mids}) OR split_part(id,':',1)='flow' AND split_part(id,':',2) IN ({fids}) OR split_part(page_key,':',1) IN ('model','model-view') AND split_part(page_key,':',2) IN ({mids})"
    body += f'CREATE TEMP TABLE cleanup_resources ON COMMIT DROP AS SELECT id FROM access_resource WHERE ({resource_condition}) AND deleted_at IS NULL;\n'
    body += guard("EXISTS(SELECT 1 FROM access_resource r JOIN cleanup_resources c ON c.id=r.parent_id WHERE r.deleted_at IS NULL AND r.kind IN ('TOP_MENU','SIDE_MENU') AND r.id NOT IN (SELECT id FROM cleanup_resources))", 'Retained child menu blocks cleanup')
    body += f"UPDATE integration_sync_plan SET enabled=false,version=version+1,updated_at=now() WHERE enabled AND action_id IN (SELECT id FROM business_action WHERE model_id IN ({mids}));\n"
    body += f"UPDATE business_action SET enabled=false,version=version+1,updated_at=now() WHERE enabled AND model_id IN ({mids});\n"
    body += f"UPDATE model_browser b SET enabled=false,updated_at=now() WHERE enabled AND EXISTS(SELECT 1 FROM model_browser_release r WHERE r.browser_id=b.id AND r.version=b.version AND r.definition->>'modelId' IN ({mids}));\n"
    body += "UPDATE access_resource SET deleted_at=now(),enabled=false,version=version+1 WHERE id IN (SELECT id FROM cleanup_resources);\n"
    body += event(plan, 'configuration', [m['id'] for m in plan['models']] + [f['id'] for f in plan['flows']], {'phase':'disable-fixture-entry'})
    tx(body)
    if rows("SELECT to_regclass('configured_change_job') AS name")[0]['name']:
        tx(f"UPDATE configured_change_job SET status='CANCELLED',last_code='FIXTURE_CLEANUP',finished_at=now() WHERE (record_id IN ({rids}) OR target_id IN ({rids})) AND status IN ('PENDING','FAILED','BLOCKED');\n" + event(plan,'configured-change',list(r['id'] for r in plan['records'])))
    # Bounded batches leave exact IDs in audit; form-change triggers remain enabled.
    pending_rows = rows(f'SELECT id FROM model_record WHERE id IN ({rids}) AND NOT archived ORDER BY id')
    for offset in range(0, len(pending_rows), 500):
        batch = [r['id'] for r in pending_rows[offset:offset+500]]
        body = guard(f"EXISTS(SELECT 1 FROM workflow_run WHERE record_id IN ({values(batch)}) AND status IN ('PENDING','RETURNED'))", 'Cannot archive running record')
        body += "SELECT set_config('xhc.fixture_cleanup_ids'," + lit(json.dumps(batch)) + ",true);\n"
        body += f"UPDATE model_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ({values(batch)}) AND NOT archived;\n"
        body += event(plan, 'model-record', batch)
        tx(body)
        if offset % 5000 == 0: print('Archived', min(offset+500,len(pending_rows)), '/', len(pending_rows), flush=True)
    body = guard(f"EXISTS(SELECT 1 FROM model_record WHERE id IN ({rids}) AND NOT archived)", 'Live fixture records remain')
    for table, ids in [('workflow_run',runids), ('business_request',bids), ('workflow_design',fids), ('business_model',mids)]:
        version = ',version=version+1,updated_at=now()' if table in ('workflow_design','business_model') else ''
        body += f'UPDATE {table} SET deleted_at=now(){version} WHERE id IN ({ids}) AND deleted_at IS NULL;\n'
    body += f"DELETE FROM inbox_message i USING notification_job j WHERE j.id=i.id AND (j.target_type='FLOW' AND j.target_id IN ({runids}) OR j.target_type='MODEL' AND j.target_id IN ({rids}));\n"
    body += event(plan, 'configuration', [m['id'] for m in plan['models']] + [f['id'] for f in plan['flows']], {'phase':'completed',**summary(plan)})
    tx(body)
    receipt = dict(planId=plan['id'], counts=summary(plan), archivedNow=len(pending_rows), backup=str(backup),
                   preservedHistory=True, remainingModels=rows('SELECT id,name FROM business_model WHERE deleted_at IS NULL ORDER BY id'),
                   remainingFlows=rows('SELECT id,name FROM workflow_design WHERE deleted_at IS NULL ORDER BY id'))
    (LOCAL / ('test-cleanup-receipt-' + plan['id'] + '.json')).write_text(json.dumps(receipt, indent=2, ensure_ascii=False),'utf-8')
    print('Cleanup completed:', summary(plan), 'archivedNow=', len(pending_rows))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if sql('SELECT current_database()||\':\'||inet_server_port();') != 'xhc_enterprise:15432':
        raise RuntimeError('Isolated local development database required')
    apply() if args.apply else prepare()
