"""Explicit local maintenance authorized 2026-11-10. Frozen IDs, backup and audit.

Prepare does not mutate the database. Apply uses the reviewed manifest only.
Business history is retained; formal configuration and imported OA people are protected.
"""
import argparse
import json
import re
import uuid
from pathlib import Path
from cleanup_test_data import ROOT, rows, sql, tx, lit, values, fingerprint, apply, event, guard

OUT = ROOT / '.local/system-cleanup-20261110'
PLAN = OUT / 'reviewed-plan.json'

def read(name):
    return json.loads((OUT / (name + '-before.json')).read_text('utf-8'))

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), 'utf-8')

def prepare():
    if PLAN.exists():
        raise RuntimeError('Frozen plan exists; do not replace it')
    objects = {}
    for filename in ['system-demo-20261030.json', 'employee-portal-demo-20261030.json', 'finance-linkage-demo-20261030.json']:
        receipt = json.loads((ROOT / '.local' / filename).read_text('utf-8'))
        for item in receipt['objects'].values():
            objects[str(item['id'])] = dict(item, source=filename)
    oa = json.loads((ROOT / '.local/oa-directory-import-20261110/import-manifest.json').read_text('utf-8'))
    # This exact record was separately confirmed by the user to be test data.
    confirmed = {'fd936acc-918b-479a-a776-80e4feee9286'}
    records = [r for r in read('records') if r['id'] in objects or r['id'] in confirmed]
    keep_records = [r for r in read('records') if r not in records]
    assert len(keep_records) == 25 and all(r['model_id'] in {'pm_indicator','pm_grade','pm_scheme','pm_template'} for r in keep_records)
    crm = read('crm')
    # Historical fixture generators verified in crm_acceptance/capacity/browser,
    # workflow_monitor_integration and configured_workspace_acceptance.
    for r in crm:
        assert r['id'] in objects or re.match(r'^(CRM-(TEST|CAP|UI-TEST)-|MON CRM (customer|contract) |研发验收-)', r['name'])
    runs = read('runs')
    assert all(r['record_id'] in {x['id'] for x in records} for r in runs)
    users = [u for u in read('users') if u['username'] not in set(oa['users']) | {'admin'}]
    assert all(re.match(r'^(employee$|demo_|hp50_|mkload_|cap_|load_|mkt_|hpt_|sct_|rdt_|mount_|pfui_|ref_|rdv_|inboxui_|catalog_|ui[0-9a-f]|dir[0-9a-f]|msg_)', u['username']) for u in users)
    orgs = [o for o in read('org') if o['id'] not in set(oa['organizations']) | {'company'}]
    assert all(o['id'] == 'example' or o['id'] in objects or re.match(r'^(SMOKE-|ACCESS-|DIR|UI|CAPACITY)',o['name']) for o in orgs)
    positions = [o for o in read('positions') if o['id'] not in set(oa['positions'])]
    assert all(re.match(r'^(ACCESS-|DIR|UI|DOC SCOPE)',o['name']) for o in positions)
    docs = [d for d in read('docs-names') if d['id'] in objects or d['title'].startswith('研发验收-')]
    calendar = read('calendar')
    assert all(d['id'] in objects or d['title'].startswith('CW-LOAD-') for d in calendar)
    categories = [c for c in read('categories') if c['id'] in objects or re.match(r'^(研发验收-|DOC TEST |自动验收)',c['name'])]
    roles = [r for r in read('roles') if re.match(r'^(DIR|UI|CAP_)',r['code'])]
    dead_models = {m['id'] for m in read('all-models') if m['deleted_at']}
    dead_flows = {m['id'] for m in read('all-flows') if m['deleted_at']} | {'demo1030_leave','demo1030_overtime'}
    actions = [x for x in read('actions') if x['model_id'] in dead_models]
    views = [x for x in read('views') if x['model_id'] in dead_models]
    connectors = read('connectors')
    assert all(re.match(r'^(accept_|retry_|slow_|sc_)',x['id']) for x in connectors)
    extensions = read('extensions')
    assert all(re.match(r'^(deepjs_|script_|tracescript_)',x['id']) for x in extensions)
    resources = []
    for r in read('resources'):
        parts = r['id'].split(':')
        if len(parts)>2 and ((parts[0]=='model' and parts[1] in dead_models) or (parts[0]=='flow' and parts[1] in dead_flows) or (parts[0]=='action' and parts[1] in {a['id'] for a in actions}) or (parts[0]=='connector' and parts[1] in {a['id'] for a in connectors}) or (parts[0]=='script' and parts[1] in {a['id'] for a in extensions})):
            resources.append(r)
    p = dict(id=str(uuid.uuid4()), authorizedBy='user-request-2026-11-10', models=[],
        flows=rows("SELECT id,name,version FROM workflow_design WHERE id IN ('demo1030_leave','demo1030_overtime') AND deleted_at IS NULL"),
        records=records,runs=runs,requests=[],crm=crm,users=users,orgs=orgs,positions=positions,documents=docs,
        calendar=calendar,notices=read('notices'),categories=categories,roles=roles,actions=actions,views=views,
        connectors=connectors,extensions=extensions,resources=resources,forms=[x for x in read('forms') if x['id']!='general-application'],
        pools=read('pools'),notifications=read('notifications'),protectedPeople=oa['users'],protectedOrganizations=oa['organizations'],
        protectedPositions=oa['positions'],preservedReferenceRecords=[r['id'] for r in keep_records],
        preservedDocuments=[d for d in read('docs-names') if d not in docs])
    assert len(p['protectedPeople']) == 26
    p['fingerprint']=fingerprint(p)
    save(PLAN,p)
    print(json.dumps({k:len(v) for k,v in p.items() if isinstance(v,list)},ensure_ascii=False))

def audit(p, kind, identifiers):
    return event(p,kind,list(identifiers),{'source':'reviewed-demo-receipts-and-test-generators'})

def apply_reviewed():
    p=json.loads(PLAN.read_text('utf-8'));expected=p.pop('fingerprint')
    assert fingerprint(p)==expected
    p['fingerprint']=expected
    assert (OUT/'backup-verified.json').exists()
    assert sql("SELECT current_database()||':'||inet_server_port()")=='xhc_enterprise:15432'
    # Protect original contacts, memberships and formal portal definitions exactly.
    protected={}
    for table,key,ids in [('app_user','username',p['protectedPeople']),('org_unit','id',p['protectedOrganizations']),('app_position','id',p['protectedPositions'])]:
        protected[table]=rows(f'SELECT * FROM {table} WHERE {key} IN ({values(ids)}) ORDER BY {key}')
    save(OUT/'protected-before.json',protected)
    # This path terminates live Flowable instances via monitored, audited commands,
    # then archives exact records with unchanged history triggers.
    apply(PLAN)
    rids=values(x['id'] for x in p['records']);crids=values(x['id'] for x in p['crm']);docs=values(x['id'] for x in p['documents'])
    body=guard(f"EXISTS(SELECT 1 FROM crm_source_import WHERE record_id IN ({crids}))",'Real source-imported CRM cannot be treated as test data')
    body+=guard(f"EXISTS(SELECT 1 FROM model_record_reference x JOIN model_record r ON r.id=x.record_id WHERE NOT r.archived AND x.crm_target IN ({crids}))",'Retained model references test CRM')
    body+=guard(f"EXISTS(SELECT 1 FROM crm_record WHERE NOT archived AND id NOT IN ({crids}) AND (customer_id IN ({crids}) OR source_id IN ({crids})))",'Retained CRM references test data')
    body+=f"UPDATE crm_record SET archived=true,version=version+1,updated_at=now() WHERE id IN ({crids}) AND NOT archived;\n"+audit(p,'crm-record',[x['id'] for x in p['crm']])
    body+=f"UPDATE enterprise_document SET archived=true,version=version+1,updated_at=now() WHERE id IN ({docs}) AND NOT archived;\n"+audit(p,'documents',[x['id'] for x in p['documents']])
    # Calendar has no deleted marker: remove exact synthetic schedules and their
    # participant links after a full database backup; command and audit history stay.
    calendars=values(x['id'] for x in p['calendar'])
    body+=f"DELETE FROM calendar_participant WHERE event_id IN ({calendars});\nDELETE FROM calendar_event WHERE id IN ({calendars});\n"+audit(p,'calendar',[x['id'] for x in p['calendar']])
    notices=values(x['id'] for x in p['notices'])
    body+=f"UPDATE collaboration_notice SET status='WITHDRAWN',version=version+1,updated_at=now() WHERE id IN ({notices}) AND status<>'WITHDRAWN';\n"+audit(p,'notice',[x['id'] for x in p['notices']])
    for key,table,column in [('users','app_user','username'),('orgs','org_unit','id'),('positions','app_position','id'),('roles','app_role','code'),('connectors','integration_connector','id'),('extensions','form_extension','id'),('actions','business_action','id'),('pools','crm_pool','id')]:
        ids=[x[column] for x in p[key]];vs=values(ids);v='access_version' if key=='users' else 'version'
        if key=='orgs':
            body+=guard(f"EXISTS(SELECT 1 FROM app_user WHERE enabled AND org_id IN ({vs}) AND username NOT IN ({values(x['username'] for x in p['users'])}))",'Real user in selected test organization')
        body+=f"UPDATE {table} SET enabled=false,{v}={v}+1 WHERE {column} IN ({vs}) AND enabled;\n"+audit(p,key,ids)
    body+=f"DELETE FROM spring_session WHERE principal_name IN ({values(x['username'] for x in p['users'])});\n"
    for category in p['categories']:
        cid=lit(category['id'])
        body+=guard(f"EXISTS(SELECT 1 FROM business_model WHERE category_id={cid} AND deleted_at IS NULL) OR EXISTS(SELECT 1 FROM workflow_design WHERE category_id={cid} AND deleted_at IS NULL) OR EXISTS(SELECT 1 FROM portal_template WHERE category_id={cid} AND deleted_at IS NULL) OR EXISTS(SELECT 1 FROM enterprise_document WHERE category_id={cid} AND NOT archived)",'Retained definition uses test category')
    body+=f"UPDATE engine_category SET deleted_at=now(),version=version+1 WHERE id IN ({values(x['id'] for x in p['categories'])}) AND deleted_at IS NULL;\n"+audit(p,'categories',[x['id'] for x in p['categories']])
    body+=f"UPDATE access_resource SET enabled=false,deleted_at=now(),version=version+1 WHERE id IN ({values(x['id'] for x in p['resources'])}) AND deleted_at IS NULL;\n"+audit(p,'resources',[x['id'] for x in p['resources']])
    body+=f"DELETE FROM form_definition WHERE id IN ({values(x['id'] for x in p['forms'])});\n"+audit(p,'legacy-test-forms',[x['id'] for x in p['forms']])
    notifications=values(x['id'] for x in p['notifications'])
    body+=f"DELETE FROM inbox_message WHERE id IN ({notifications});\n"+audit(p,'test-inbox',[x['id'] for x in p['notifications']])
    body+=f"UPDATE notification_job SET status='SUPPRESSED',error_code='USER_SAMPLE_CLEANUP' WHERE status IN ('PENDING','FAILED') AND (target_id IN ({rids}) OR recipient IN ({values(x['username'] for x in p['users'])}));\n"
    body+=guard("NOT EXISTS(SELECT 1 FROM app_user u JOIN user_role r ON r.username=u.username WHERE u.username='admin' AND u.enabled AND r.role_code='ADMIN')",'Administrator recovery protection')
    tx(body)
    for table,key,ids in [('app_user','username',p['protectedPeople']),('org_unit','id',p['protectedOrganizations']),('app_position','id',p['protectedPositions'])]:
        assert protected[table]==rows(f'SELECT * FROM {table} WHERE {key} IN ({values(ids)}) ORDER BY {key}')
    save(OUT/'completed.json',dict(planId=p['id'],protectedOaPeople=26,protectedOrganizations=31,protectedPositions=19,historyRetained=True,counts={k:len(v) for k,v in p.items() if isinstance(v,list)}))
    print('Reviewed sample cleanup complete; imported OA records unchanged.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    apply_reviewed() if args.apply else prepare()
