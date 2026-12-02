"""Sequential, audited engine regression runner; never runs unreviewed legacy suites."""
import argparse
import ast
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/verification/engines-full-regression-20261117'
OUT.mkdir(parents=True, exist_ok=True)
BASELINE = ROOT / '.local/engines-full-regression-baseline.json'
TABLES = {
    'business_model': 'id', 'workflow_design': 'id',
    'model_ledger_configuration': 'model_id', 'model_flow_entry': 'model_id',
    'model_release': "model_id || ':' || version", 'workflow_release': "workflow_id || ':' || version",
    'portal_template': 'id', 'engine_category': 'id',
}


def snapshot():
    from fixture_cleanup import rows
    result = {}
    for table, key in TABLES.items():
        result[table] = {str(r['key']): r['hash'] for r in rows(
            f'SELECT {key} AS key, md5(to_jsonb(t)::text) AS hash FROM {table} t')}
    result['menus'] = {r['key']: r['hash'] for r in rows("SELECT id AS key, md5((to_jsonb(t)-'version')::text) AS hash FROM access_resource t WHERE kind IN ('TOP_MENU','SIDE_MENU')")}
    result['rules'] = {r['key']: r['hash'] for r in rows("SELECT resource_id AS key, md5(jsonb_agg(to_jsonb(t)-'id' ORDER BY subject_type,subject_id,min_level,max_level,include_descendants)::text) AS hash FROM access_rule t GROUP BY resource_id")}
    return result


def baseline():
    if BASELINE.exists():
        raise RuntimeError('Baseline exists: do not overwrite the original comparison point')
    data = snapshot()
    BASELINE.write_text(json.dumps(data, indent=2), 'utf8')
    (OUT / 'baseline-counts.json').write_text(json.dumps({k: len(v) for k, v in data.items()}, indent=2), 'utf8')
    print('Baseline captured', {k: len(v) for k, v in data.items()}, flush=True)


def verify():
    original = json.loads(BASELINE.read_text('utf8')); current = snapshot()
    allowed_path=OUT/'authorized-config-changes.json'
    allowed=json.loads(allowed_path.read_text('utf8')) if allowed_path.exists() else {}
    preserved_path=OUT/'preserved-concurrent-changes.json'
    preserved=json.loads(preserved_path.read_text('utf8')) if preserved_path.exists() else []
    # Do not overwrite an administrator's subsequent edits, nor silently count
    # them as regression-authored changes. Require the reviewed exact snapshot.
    for item in preserved:
        table,key=item['table'],item['key']
        assert allowed.get(table,{}).get(key)==item['previousAuthorizedHash'], 'Preserved change predecessor differs'
        assert current[table].get(key)==item['observedHash'], 'Preserved change drifted again: '+table+'/'+key
        allowed[table][key]=item['observedHash']
    for table, expected in allowed.items():
        for key, value in expected.items():
            assert current[table].get(key)==value, 'Authorized change drifted: '+table+'/'+key
            original[table][key]=value
    changed = {t: [k for k, v in values.items() if current[t].get(k) != v] for t, values in original.items()}
    result = dict(checkedAt=dt.datetime.now().isoformat(), changed=changed, unchanged=not any(changed.values()), preservedConcurrentChanges=preserved)
    (OUT / 'baseline-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
    assert result['unchanged'], 'Existing configuration changed; inspect before reporting completion'


def child(name):
    if name.startswith('legacy_'):
        from legacy_engine_isolation import run_isolated
        return run_isolated(name.removeprefix('legacy_'), OUT / name)
    # Route every suite's OUT assignment into this run's own evidence directory.
    # The executable test logic and assertions are unchanged.
    path = ROOT / 'tests' / (name + '.py')
    tree = ast.parse(path.read_text('utf8'))
    target = OUT / name; target.mkdir(exist_ok=True)
    class OutputPath(ast.NodeTransformer):
        def visit_Assign(self, node):
            if any(isinstance(t, ast.Name) and t.id == 'OUT' for t in node.targets):
                is_file = '.json' in ast.unparse(node.value)
                value = str(target / 'checks.json') if is_file else str(target)
                node.value = ast.Call(func=ast.Name(id='_RegressionPath', ctx=ast.Load()), args=[ast.Constant(value)], keywords=[])
            return node
    tree = ast.fix_missing_locations(OutputPath().visit(tree))
    scope = dict(__name__='__main__', __file__=str(path), _RegressionPath=Path)
    exec(compile(tree, str(path), 'exec'), scope)


def run(names):
    report = OUT / 'suite-results.json'
    results = json.loads(report.read_text('utf8')) if report.exists() else []
    for name in names:
        started = time.monotonic(); log = OUT / (name + '.log')
        print('START ' + name, flush=True)
        with log.open('w', encoding='utf8') as output:
            proc = subprocess.run([sys.executable, __file__, '--child', name], cwd=ROOT,
                env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, stdout=output, stderr=subprocess.STDOUT)
        content = log.read_text('utf8')
        item = dict(suite=name, at=dt.datetime.now().isoformat(), seconds=round(time.monotonic()-started, 2),
            exitCode=proc.returncode, passedChecks=sum(line.startswith('PASS ') and line != 'PASS admin login' for line in content.splitlines()),
            log=str(log.relative_to(ROOT)))
        results.append(item); report.write_text(json.dumps(results, ensure_ascii=False, indent=2), 'utf8')
        print(('PASS ' if proc.returncode==0 else 'FAIL ') + json.dumps(item, ensure_ascii=False), flush=True)
        if proc.returncode:
            print('\n'.join(content.splitlines()[-18:]), flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline',action='store_true');p.add_argument('--verify',action='store_true');p.add_argument('--child');p.add_argument('suites',nargs='*');args=p.parse_args()
    if args.baseline: baseline()
    elif args.verify: verify()
    elif args.child: child(args.child)
    else: run(args.suites)
