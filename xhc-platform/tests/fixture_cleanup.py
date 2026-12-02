"""Exact-ID finally cleanup for isolated local modeling/workflow tests.

Register each created object immediately. Do not infer fixtures from global
before/after database differences, which could include concurrent user work.
"""
import json
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from cleanup_test_data import apply, rows, values, fingerprint, KEEP_MODELS, KEEP_FLOWS


class FixtureCleanup:
    def __init__(self):
        self.models = set()
        self.flows = set()
        self.records = set()
        self.runs = set()
        self.requests = set()
        self.id = str(uuid.uuid4())
        self.path = ROOT / '.local' / ('fixture-cleanup-' + self.id + '.json')

    def register(self, kind, identifier):
        if kind not in ('models', 'flows', 'records', 'runs', 'requests'):
            raise ValueError('Unsupported fixture kind')
        if kind == 'models' and identifier in KEEP_MODELS or kind == 'flows' and identifier in KEEP_FLOWS:
            raise ValueError('Formal configurations must never be registered for cleanup')
        getattr(self, kind).add(str(identifier))
        self.path.with_suffix('.registered.json').write_text(json.dumps(
            {k: sorted(getattr(self, k)) for k in ('models','flows','records','runs','requests')},
            indent=2), 'utf-8')
        return identifier

    def cleanup(self):
        if not any(getattr(self,k) for k in ('models','flows','records','runs','requests')):
            return
        mids, fids = values(self.models), values(self.flows)
        records = rows(f"""SELECT id,model_id,version,archived FROM model_record WHERE model_id IN ({mids})
          OR id IN ({values(self.records)}) OR id IN (SELECT record_id FROM workflow_run
            WHERE workflow_id IN ({fids}) OR id IN ({values(self.runs)})) ORDER BY id""")
        plan = dict(id=self.id,
                    models=rows(f'SELECT id,name,version FROM business_model WHERE id IN ({mids})'),
                    flows=rows(f'SELECT id,name,version FROM workflow_design WHERE id IN ({fids})'),
                    records=records,
                    runs=rows(f"SELECT id,workflow_id,status FROM workflow_run WHERE workflow_id IN ({fids}) OR id IN ({values(self.runs)}) OR record_id IN ({values(r['id'] for r in records)})"),
                    requests=rows(f'SELECT id,title,status FROM business_request WHERE id IN ({values(self.requests)})'),
                    preservedModels=sorted(KEEP_MODELS),preservedFlows=sorted(KEEP_FLOWS))
        plan['fingerprint']=fingerprint(plan)
        self.path.write_text(json.dumps(plan,ensure_ascii=False,indent=2),'utf-8')
        apply(self.path)
        remaining=rows(f"SELECT id FROM model_record WHERE id IN ({values(r['id'] for r in records)}) AND NOT archived")
        remaining+=rows(f'SELECT id FROM business_model WHERE id IN ({mids}) AND deleted_at IS NULL')
        remaining+=rows(f'SELECT id FROM workflow_design WHERE id IN ({fids}) AND deleted_at IS NULL')
        if remaining:
            raise AssertionError('Fixture cleanup did not finish; see exact-ID manifest')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cleanup()
