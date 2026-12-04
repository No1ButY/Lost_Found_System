from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlencode
import urllib.request

from mysql_database import ROOT, connect, reset_test_database
from seed_semantic_demo import seed
from verify_account_upgrade import Client


def main():
    parser = argparse.ArgumentParser(description='Verify zero-title-overlap demonstration cases with real MySQL, HTTP and local GTE.')
    parser.add_argument('--config', type=Path, default=ROOT / 'data/database-test.json')
    args = parser.parse_args()
    reset_test_database(args.config)
    work = ROOT / 'target' / ('semantic-mysql-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    home = work / 'data-home'
    (home / 'data').mkdir(parents=True)
    seed(home / 'data', args.config)
    fixture = json.loads((ROOT / 'ai/semantic-demo-cases.json').read_text(encoding='utf-8'))
    environment = {key: value for key, value in os.environ.items() if not key.startswith('LOSTFOUND_DB_')}
    environment['LOSTFOUND_DB_CONFIG'] = str(args.config.resolve())
    powershell = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File']
    start = powershell + [str(ROOT / 'scripts/start.ps1'), '-DataHome', str(home), '-Port', '18091', '-AiPort', '18791', '-NoBrowser']
    stop = powershell + [str(ROOT / 'scripts/stop.ps1'), '-DataHome', str(home)]
    cases = []
    fallback = []

    def run(command):
        with tempfile.TemporaryFile() as log:
            result = subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT, timeout=240)
            log.seek(0)
            print(log.read().decode('utf-8', errors='replace'), flush=True)
        if result.returncode:
            raise RuntimeError('Isolated semantic verification service operation failed.')

    try:
        run(start)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:18791/health', timeout=10) as response:
            model_health = json.load(response)
        assert model_health['model'] == 'thenlper/gte-base-zh' and model_health['dimension'] == 768
        guest = Client('http://127.0.0.1:18091')
        for expected in fixture['cases']:
            query, title = expected['query'], expected['target_title']
            assert not set(query) & set(title), (query, title)
            response = guest.call('/api/items?' + urlencode({'q': query, 'type': 'FOUND', 'pageSize': 50}))
            ranked = response['items']
            found = next((item for item in ranked if item['title'] == title), None)
            public = title + ' ' + expected['category'] + ' ' + expected['description'] + ' 图书馆二楼'
            grams = [query[index:index+2] for index in range(len(query)-1)]
            lexical_hits = [gram for gram in grams if gram in public]
            case = {'query': query, 'target_title': title, 'title_character_overlap': [], 'lexical_hits': lexical_hits,
                'mode': response['mode'], 'retrieved': found is not None,
                'rank': next((index + 1 for index, item in enumerate(ranked) if item['title'] == title), None),
                'semantic_score': found.get('semantic_score') if found else None, 'reasons': found.get('reasons') if found else [],
                'returned_titles': [item['title'] for item in ranked]}
            cases.append(case)
            print(json.dumps(case, ensure_ascii=False), flush=True)
        negative = guest.call('/api/items?' + urlencode({'q': fixture['negative_query'], 'type': 'FOUND'}))
        with closing(connect(config=args.config)) as connection:
            before = connection.execute("SELECT COUNT(*) AS total FROM items WHERE hidden_features LIKE 'semantic-v1:%'").fetchone()['total']
            connection.execute("UPDATE items SET status='CLOSED' WHERE hidden_features='semantic-v1:drink:LOST'")
            connection.execute("UPDATE users SET password_hash='repeat-import-preservation-fixture' WHERE username='semantic_owner'")
            connection.commit()
        seed(home / 'data', args.config)
        with closing(connect(config=args.config)) as connection:
            after = connection.execute("SELECT COUNT(*) AS total FROM items WHERE hidden_features LIKE 'semantic-v1:%'").fetchone()['total']
            assert connection.execute("SELECT status FROM items WHERE hidden_features='semantic-v1:drink:LOST'").fetchone()['status'] == 'CLOSED'
            assert connection.execute("SELECT password_hash FROM users WHERE username='semantic_owner'").fetchone()['password_hash'] == 'repeat-import-preservation-fixture'
        assert before == after == 8
        run(stop)
        run(start + ['-WithoutAI'])
        for expected in fixture['cases']:
            response = guest.call('/api/items?' + urlencode({'q': expected['query'], 'type': 'FOUND', 'pageSize': 50}))
            fallback.append({'query': expected['query'], 'mode': response['mode'], 'total': response['total']})
    finally:
        run(stop)
    report = {'date': datetime.now().isoformat(timespec='seconds'), 'database': 'MySQL', 'model': model_health['model'], 'revision': model_health['revision'], 'dimension': model_health['dimension'],
        'cases': cases, 'negative_query': fixture['negative_query'], 'negative_total': negative['total'],
        'keyword_fallback': fallback, 'seed_repeat_preserves_records': True, 'seed_repeat_preserves_password_and_state': True,
        'services_stopped': True, 'work': work.relative_to(ROOT).as_posix(),
        'independent_accuracy_evaluation': False}
    (ROOT / 'docs/MySQL语义演示验收.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    assert all(case['retrieved'] and case['mode'] == 'hybrid' and not case['lexical_hits'] and case['rank'] <= 5 for case in cases), 'Some semantic cases were not retrieved; consult the recorded results.'
    assert negative['total'] == 0
    assert all(case['mode'] == 'keyword' and case['total'] == 0 for case in fallback)
    print('VERIFIED: four zero-overlap semantic cases, unrelated query and repeat-safe SQL seed.')


if __name__ == '__main__':
    main()
