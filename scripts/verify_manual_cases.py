"""Read-only HTTP checks over imported manual image cases (plus test-account login)."""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode

from PIL import Image

from mysql_database import ROOT, TABLES, connect, writable_columns
from verify_account_upgrade import Client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8080')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'data/manual-photo-fixtures.json').read_text(encoding='utf-8'))
    fixture = json.loads((ROOT / 'fixtures/manual-cases/cases.json').read_text(encoding='utf-8'))
    identities = {row['key']: row['id'] for row in manifest['items']}
    guest = Client(args.base)
    credentials = json.loads((ROOT / 'data/manual-photo-credentials.json').read_text(encoding='utf-8'))
    clients = {}
    for role, account in credentials.items():
        client = Client(args.base)
        client.login(account['username'], account['password'])
        clients[role] = client
    media, privacy = [], []
    for entry, definition in zip(manifest['items'], fixture['items'], strict=True):
        private = entry['status'] in ('PENDING', 'REJECTED')
        for identifier, source in zip(entry['images'], definition['images'], strict=True):
            path = '/media/' + str(identifier)
            if private:
                try:
                    guest.opener.open(args.base + path, timeout=10)
                    raise AssertionError('Private image exposed: ' + path)
                except HTTPError as error:
                    assert error.code == 403, error.code
                privacy.append(identifier)
            client = clients[entry['owner']] if private else guest
            with client.opener.open(args.base + path, timeout=10) as response:
                content = response.read()
                assert response.headers.get_content_type() == 'image/png'
            assert content == (ROOT / 'fixtures/manual-cases' / source).read_bytes()
            with Image.open(BytesIO(content)) as image:
                image.verify()
            media.append(identifier)
    pages, result_ids, total = [], [], None
    page = 1
    while True:
        response = guest.call('/api/items?' + urlencode({'page': page, 'pageSize': 12}))
        total = response['total'] if total is None else total
        assert response['total'] == total
        pages.append(len(response['items']))
        result_ids += [row['id'] for row in response['items']]
        if len(result_ids) >= total:
            break
        assert len(response['items']) == 12
        page += 1
    assert len(result_ids) == len(set(result_ids)) == total
    assert {row['id'] for row in manifest['items'] if row['status'] == 'OPEN'} <= set(result_ids)
    queries = json.loads((ROOT / 'fixtures/manual-cases/queries.json').read_text(encoding='utf-8'))['cases']
    results = []
    for case in queries:
        response = guest.call('/api/items?' + urlencode({'q': case['q'], 'pageSize': 50}))
        actual = {row['id'] for row in response['items']}
        missing = [key for key in case['expected'] if identities[key] not in actual]
        unwanted = [key for key in case['excluded'] if identities[key] in actual]
        if case.get('emptyWithinFixtures'):
            unwanted = [key for key, identifier in identities.items() if identifier in actual]
        results.append({**case, 'mode': response['mode'], 'total': response['total'], 'missing': missing, 'unwanted': unwanted, 'passed': not missing and not unwanted})
    # Existing rows, including password hashes, must remain byte-for-byte equivalent.
    baseline = json.loads(Path(manifest['backup']).read_text(encoding='utf-8'))
    connection = connect(ROOT / 'data')
    try:
        preserved = {}
        for table in TABLES:
            columns = writable_columns(connection, table)
            rows = connection.execute('SELECT ' + ','.join('`' + name + '`' for name in columns) + ' FROM `' + table + '`').fetchall()
            key = (lambda row: (row['item_id'], row['attachment_id'])) if table == 'item_images' else (lambda row: row['id'])
            current = {key(row): row for row in rows}
            assert all(current.get(key(row)) == row for row in baseline['tables'][table]['rows']), table
            preserved[table] = len(baseline['tables'][table]['rows'])
    finally:
        connection.close()
    report = {'items': 52, 'imagesVerified': len(media), 'guestPrivateImagesDenied': len(privacy), 'publicTotal': total,
              'pageCounts': pages, 'oldRowsPreserved': preserved, 'queries': results,
              'queryPass': sum(row['passed'] for row in results), 'queryCount': len(results),
              'visual': 'PNG contact sheet inspected; live browser manual acceptance remains pending'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'queries'}, ensure_ascii=False))
    for row in results:
        print(row['key'], 'PASS' if row['passed'] else 'FAIL', row['q'], 'missing=', row['missing'], 'unwanted=', row['unwanted'])
    if report['queryPass'] != report['queryCount']:
        raise SystemExit('Some frozen manual search checks failed; inspect the saved report.')


if __name__ == '__main__':
    main()
