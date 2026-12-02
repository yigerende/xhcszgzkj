"""Explicit reviewed OA customer migration. Reads ignored snapshots; writes only audited local APIs.

Never contacts or mutates the old OA. Replays use stable source identities and frozen content.
Real imported objects must be protected from test-data cleanup.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from smoke import login, call

OUT = ROOT / '.local/oa-crm-import-20261110'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    plan_bytes = (OUT / 'import-plan.json').read_bytes()
    plan = json.loads(plan_bytes)
    assert len(plan['customers']) == 562 and plan['excluded'] == 337
    assert all(x['customer']['status'] in {'潜在客户', '商机推进', '合作中', '未分类'} for x in plan['customers'])
    if not args.apply:
        print('Reviewed 562 non-pool customers and 231 linked external contacts; no changes')
        return
    assert json.loads((OUT / 'backup-verified.json').read_text('utf-8'))['restoreListVerified']
    fp = hashlib.sha256(plan_bytes).hexdigest()
    path = OUT / 'import-manifest.json'
    receipt = json.loads(path.read_text('utf-8')) if path.exists() else {'source': 'weaver_oa', 'planSha256': fp, 'customers': {}, 'contacts': {}, 'requests': [], 'realBusinessData': True, 'cleanupProtected': True}
    assert receipt['planSha256'] == fp
    session = login('admin')

    def save():
        path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), 'utf-8')

    def post(body):
        response = call(session, 'POST', '/api/admin/crm/source-import', json=body)
        receipt['requests'].append({'kind': body['kind'], 'sourceId': body['sourceId'], 'requestId': response.headers.get('X-Request-Id'), 'status': response.status_code})
        save()
        if response.status_code != 200:
            (OUT / 'import-error.json').write_text(response.text, 'utf-8')
            raise RuntimeError(f"Import stopped at {body['kind']} source {body['sourceId']}, HTTP {response.status_code}; exact receipt retained")
        return response.json()

    for index, entry in enumerate(plan['customers']):
        body = entry['customer']
        sid = body['sourceId']
        if sid not in receipt['customers']:
            result = post(body)
            receipt['customers'][sid] = {'id': result['id'], 'owner': body['owner'], 'ownerPending': body['owner'] is None}
            save()
        target = receipt['customers'][sid]['id']
        for contact in entry['contacts']:
            cid = str(contact.get('id') or contact['contacterid'])
            if cid in receipt['contacts']:
                assert receipt['contacts'][cid]['customerSourceId'] == sid
                continue
            labels = {'firstname': '姓名', 'jobtitle': '岗位', 'contacteremail': '电子邮件', 'phoneoffice': '办公室电话', 'phonehome': '住宅电话', 'mobilephone': '移动电话', 'main': '主联系人'}
            source_values = [{'key': k, 'label': label, 'value': str(contact.get(k) or '')} for k, label in labels.items() if contact.get(k) not in (None, '')]
            data = {'position': contact.get('jobtitle') or '', 'phone': contact.get('mobilephone') or contact.get('phoneoffice') or '', 'email': contact.get('contacteremail') or ''}
            payload = dict(sourceSystem='weaver_oa', sourceId=cid, kind='contacts', name=contact['firstname'], status='有效', owner=body['owner'], sourceOwnerId=body['sourceOwnerId'], sourceOwnerName=body['sourceOwnerName'], customerId=target, createdAt=None, lastFollowAt=None, data=data, sourceValues=source_values)
            result = post(payload)
            receipt['contacts'][cid] = {'id': result['id'], 'customerSourceId': sid, 'customerId': target}
            save()
        if index % 50 == 0:
            print(f"Imported customers {len(receipt['customers'])}/562; contacts {len(receipt['contacts'])}/231", flush=True)
    assert len(receipt['customers']) == 562 and len(receipt['contacts']) == 231
    receipt['complete'] = True
    save()
    print('Imported and protected 562 real customers and 231 external contacts', flush=True)


if __name__ == '__main__':
    main()
