"""Exercise the live authorization SQL against transaction-local policy fixtures.

No real users, roles, menus or business data are changed. Temporary tables shadow
the real relations on this connection and disappear at rollback.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from cleanup_test_data import sql


def main():
    source = (ROOT / 'server/src/main/java/com/xinhuachao/platform/identity/AccessPolicy.java').read_text('utf-8')
    query = source.split('var rows=db.sql("""', 1)[1].split('""")', 1)[0].replace(':u', "'policy_fixture'")
    setup = """
BEGIN;
CREATE TEMP TABLE org_unit(id text,parent_id text,enabled boolean);
CREATE TEMP TABLE app_user(username text,org_id text,enabled boolean,security_level int);
CREATE TEMP TABLE app_role(code text,enabled boolean);
CREATE TEMP TABLE user_role(username text,role_code text);
CREATE TEMP TABLE app_position(id text,org_id text,enabled boolean);
CREATE TEMP TABLE user_position(username text,position_id text);
CREATE TEMP TABLE access_resource(id text,parent_id text,kind text,page_key text,enabled boolean,deleted_at timestamptz,min_level int);
CREATE TEMP TABLE access_rule(resource_id text,subject_type text,subject_id text,include_descendants boolean,min_level int,max_level int);
INSERT INTO org_unit VALUES ('root',NULL,true),('dept','root',true),('other',NULL,true);
INSERT INTO app_user VALUES ('policy_fixture','dept',true,50);
INSERT INTO app_role VALUES ('R',true),('DISABLED',false);
INSERT INTO user_role VALUES ('policy_fixture','R'),('policy_fixture','DISABLED');
INSERT INTO app_position VALUES ('P','dept',true);
INSERT INTO user_position VALUES ('policy_fixture','P');
INSERT INTO access_resource(id,kind,enabled,min_level) VALUES ('leaf','SIDE_MENU',true,0);
"""
    cases = [
        ('all', 'ALL', '*', False, 0, 100, '', True, 1),
        ('specific user', 'USER', 'policy_fixture', False, 0, 100, '', True, 1),
        ('another user', 'USER', 'other', False, 0, 100, '', False, 1),
        ('active role', 'ROLE', 'R', False, 0, 100, '', True, 1),
        ('disabled role', 'ROLE', 'DISABLED', False, 0, 100, '', False, 1),
        ('active position', 'POSITION', 'P', False, 0, 100, '', True, 1),
        ('disabled position', 'POSITION', 'P', False, 0, 100, "UPDATE app_position SET enabled=false;", False, 1),
        ('position in disabled org', 'POSITION', 'P', False, 0, 100, "UPDATE app_position SET org_id='other';UPDATE org_unit SET enabled=false WHERE id='other';", False, 1),
        ('own department', 'DEPARTMENT', 'dept', False, 0, 100, '', True, 1),
        ('ancestor without descendants', 'DEPARTMENT', 'root', False, 0, 100, '', False, 1),
        ('ancestor includes descendants', 'DEPARTMENT', 'root', True, 0, 100, '', True, 1),
        ('branch includes descendants', 'BRANCH', 'root', True, 0, 100, '', True, 1),
        ('unrelated department', 'DEPARTMENT', 'other', True, 0, 100, '', False, 1),
        ('below rule security level', 'ALL', '*', False, 51, 100, '', False, 1),
        ('above rule security level', 'ALL', '*', False, 0, 49, '', False, 1),
        ('security boundary inclusive', 'ALL', '*', False, 50, 50, '', True, 1),
        ('disabled account', 'ALL', '*', False, 0, 100, 'UPDATE app_user SET enabled=false;', False, 0),
        ('disabled ancestor', 'ALL', '*', False, 0, 100, "UPDATE org_unit SET enabled=false WHERE id='root';", False, 0),
        ('deleted resource remains disabled', 'ALL', '*', False, 0, 100, 'UPDATE access_resource SET deleted_at=now();', False, 1),
        ('unmounted function remains disabled', 'ALL', '*', False, 0, 100, "UPDATE access_resource SET kind='FUNCTION',page_key='model:fixture';", False, 1),
    ]
    commands = [setup]
    for i, (_, kind, subject, descendants, low, high, change, _, _) in enumerate(cases):
        commands.append(f"SAVEPOINT fixture_case;INSERT INTO access_rule VALUES ('leaf','{kind}','{subject}',{str(descendants).lower()},{low},{high});{change}")
        commands.append(f"SELECT json_build_object('case',{i},'rows',count(*),'allowed',coalesce(bool_or(matched AND enabled AND security_level>=min_level),false)) FROM ({query}) policy;")
        commands.append('ROLLBACK TO fixture_case;')
    commands.append('ROLLBACK;')
    results = [json.loads(line) for line in sql('\n'.join(commands)).splitlines() if line.startswith('{')]
    assert len(results) == len(cases)
    for result, case in zip(results, cases):
        result['name'] = case[0]
        result['passed'] = result['allowed'] == case[7] and result['rows'] == case[8]
    out = ROOT / 'docs/verification/performance-management/permission-semantics.json'
    out.write_text(json.dumps(results, indent=2), 'utf-8')
    assert all(r['passed'] for r in results), results
    print(f'{len(results)} real SQL policy scenarios passed; no persistent fixture writes.')


if __name__ == '__main__':
    main()
