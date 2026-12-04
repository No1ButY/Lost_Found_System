"""Read-only before/after checks for the authorized desktop test deployment."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.parse import urlencode
import urllib.request

from mysql_database import ROOT, TABLES, Connection, settings


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def request(port, route, values=None):
    url = f'http://127.0.0.1:{port}{route}'
    if values:
        url += '?' + urlencode(values)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=90) as response:
        return json.load(response)


def metrics(rows):
    positives = [row for row in rows if row['primary_relevant']]
    negatives = [row for row in rows if not row['relevant']]
    return {
        'queries': len(rows), 'positive_queries': len(positives),
        'found': sum(bool(set(row['returned_ids']) & set(row['primary_relevant'])) for row in positives),
        'all_found': sum(set(row['primary_relevant']) <= set(row['returned_ids']) for row in positives),
        'target_pairs': sum(len(row['primary_relevant']) for row in positives),
        'recalled_pairs': sum(len(set(row['returned_ids']) & set(row['primary_relevant'])) for row in positives),
        'negative_queries': len(negatives),
        'negative_with_results': sum(bool(row['returned_ids']) for row in negatives),
        'negative_items': sum(len(row['returned_ids']) for row in negatives),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['before', 'after'])
    parser.add_argument('--desktop', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    desktop = args.desktop.resolve()
    expected = Path(r'C:\Users\zgc20\Desktop\测试\GTE旧规则合并版-20261203').resolve()
    if desktop != expected:
        raise RuntimeError('Only the specifically authorized desktop test copy is supported.')
    work = args.work.resolve()
    if not work.is_relative_to((ROOT / 'target').resolve()):
        raise RuntimeError('Evidence must be written inside the formal target directory.')
    work.mkdir(parents=True, exist_ok=True)
    project = desktop / '项目'
    frozen_path = desktop / '测试记录/简短物品名-20261204/frozen-short-queries.json'
    frozen = read(frozen_path)
    health = request(18082, '/api/health')
    model = request(18782, '/health')
    assert health['ok'] and health['ai'] and model['model'] == 'thenlper/gte-base-zh'
    public = request(18082, '/api/items', {'pageSize': 50})
    assert public['total'] == 46
    assert {row['id']: row for row in public['items']} == {row['id']: row for row in frozen['items']}
    for key in list(os.environ):
        if key.startswith('LOSTFOUND_DB_'):
            os.environ.pop(key)
    values = settings(config=project / 'data/database.json')
    if values['database'] != 'lostfound_test_merge_20261203_gteold_231052':
        raise RuntimeError('Unexpected desktop test database.')
    database = {}
    with closing(Connection(values)) as connection:
        connection.execute('SET TRANSACTION READ ONLY')
        connection.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        for table in TABLES:
            content = connection.execute('SELECT * FROM ' + table).fetchall()
            encoded = sorted(json.dumps(row, ensure_ascii=False, sort_keys=True, default=str) for row in content)
            database[table] = {'rows': len(content), 'sha256': hashlib.sha256('\n'.join(encoded).encode()).hexdigest()}
        connection.rollback()
    paths = [
        ROOT / 'src/main/java/cn/campus/lostfound/Search.java',
        ROOT / 'src/main/java/cn/campus/lostfound/SearchText.java',
        ROOT / 'ai/service.py', ROOT / 'models/gte-base-zh/manifest.json',
        ROOT / 'target/lost-found-1.0.0.jar', ROOT / 'data/database.json',
        project / 'ai/service.py', project / 'models/gte-base-zh/manifest.json',
        project / 'models/gte-base-zh/model.safetensors', project / 'data/database.json',
    ]
    protected = {str(path): digest(path) for path in paths}
    records = []
    for entry in frozen['queries']:
        started = time.perf_counter()
        actual = request(18082, '/api/items', {'q': entry['query'], 'pageSize': 50})
        assert actual['mode'] == 'hybrid' and actual['minScore'] == 36
        assert actual['total'] == len(actual['items'])
        if args.phase == 'after':
            assert all(row['itemScore'] >= 36 for row in actual['items'])
        records.append({**entry, 'returned_ids': [row['id'] for row in actual['items']],
                        'actual': actual, 'http_seconds': round(time.perf_counter() - started, 4)})
        if len(records) % 20 == 0:
            print(f'{args.phase}: {len(records)}/102 short queries', flush=True)
    assert {row['id']: row for row in request(18082, '/api/items', {'pageSize': 50})['items']} == {
        row['id']: row for row in frozen['items']}
    summary = {
        'date': datetime.now().isoformat(timespec='seconds'), 'phase': args.phase,
        'model': model, 'health': health, 'frozen_sha256': digest(frozen_path),
        'metrics': metrics(records), 'database_fingerprints': database, 'protected_files': protected,
        'scope': 'Real desktop HTTP/GTE and read-only existing MySQL data; fixed synthetic cases, not independent accuracy.',
    }
    save(work / (args.phase + '-results.json'), records)
    save(work / (args.phase + '-summary.json'), summary)
    save(work / (args.phase + '-public.json'), public)
    if args.phase == 'after':
        before = read(work / 'before-summary.json')
        assert before['database_fingerprints'] == database, 'Database contents changed'
        assert before['protected_files'] == protected, 'Protected source/model/config changed'
        assert before['frozen_sha256'] == summary['frozen_sha256'] and before['model'] == model
        checks = []
        known = {row['query']: row['actual'] for row in records}
        for alias in ('饭卡', '校园卡', '充电头', '耳塞', '随身碟', '拍子'):
            assert known[alias]['total'] > 0
        checks.append('Six formerly missing/common aliases return candidates')
        power = request(18082, '/api/items', {'q': '充电宝', 'pageSize': 50})
        assert power['items'] and all('充电仓' not in row['title'] for row in power['items'])
        checks.append('Charging-case accessory excluded from power-bank query')
        contextual = request(18082, '/api/items', {'q': '2026-12-01在图书馆丢的充电宝', 'pageSize': 50})
        assert {row['id']: row['itemScore'] for row in power['items']} == {
            row['id']: row['itemScore'] for row in contextual['items']}
        checks.append('Location/date preserves object membership and itemScore')
        first = request(18082, '/api/items', {'q': '充电宝', 'pageSize': 1})
        second = request(18082, '/api/items', {'q': '充电宝', 'pageSize': 1, 'page': 2})
        assert first['total'] == second['total'] == power['total']
        assert [row['id'] for row in first['items'] + second['items']] == [row['id'] for row in power['items'][:2]]
        checks.append('Filtering/counting/pagination agree')
        for filters in ({'type': 'LOST'}, {'location': '不存在的地点'}, {'from': '2099-01-01'}):
            assert request(18082, '/api/items', {'q': '充电宝', **filters})['total'] == 0
        checks.append('Explicit type/location/date conditions stay strict')
        assert request(8080, '/api/health')['ok']
        assert request(8765, '/health')['model'] == 'thenlper/gte-base-zh'
        checks.append('Formal GTE website and model remain healthy')
        summary['functional_checks'] = checks
        summary['data_unchanged'] = True
        save(work / 'after-summary.json', summary)
        save(work / 'comparison.json', {'before': before['metrics'], 'after': summary['metrics'],
                                       'checks': checks, 'database_unchanged': True,
                                       'protected_files_unchanged': True, 'model_unchanged': True})
    print(json.dumps(summary['metrics'], ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
