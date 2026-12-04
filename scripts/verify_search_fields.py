"""Verify staged search over real HTTP, a dedicated MySQL test database and local GTE."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlencode
import urllib.request

from mysql_database import ROOT, connect, reset_test_database, settings
from verify_account_upgrade import Client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=ROOT / 'data/database-test.json')
    parser.add_argument('--java', default='java.exe')
    parser.add_argument('--port', type=int, default=18094)
    parser.add_argument('--ai-port', type=int, default=18794)
    args = parser.parse_args()
    runtime = args.runtime_root.resolve()
    if not runtime.is_relative_to((ROOT / 'target').resolve()):
        raise RuntimeError('The runtime must be an isolated build inside target.')
    jar = runtime / 'target/lost-found-1.0.0.jar'
    if not jar.is_file():
        raise RuntimeError('Build the isolated runtime first.')
    test = settings(config=args.config)
    business_config = ROOT / 'data/database.json'
    if business_config.is_file() and test['database'] == settings(config=business_config)['database']:
        raise RuntimeError('Test and business database names must differ.')
    for port in (args.port, args.ai_port):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    reset_test_database(args.config)
    work = runtime.parent / ('http-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    work.mkdir()
    processes = []
    checks = []
    base = f'http://127.0.0.1:{args.port}'
    ai = f'http://127.0.0.1:{args.ai_port}'
    environment = {key: value for key, value in os.environ.items() if not key.startswith('LOSTFOUND_DB_')}
    environment['LOSTFOUND_DB_CONFIG'] = str(args.config.resolve())
    environment.pop('LOSTFOUND_ADMIN_PASSWORD', None)

    def launch(command, label):
        with (work / (label + '.log')).open('wb') as log:
            process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=log,
                                       stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        processes.append(process)
        return process

    def wait(url, process):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for attempt in range(240):
            if process.poll() is not None:
                raise RuntimeError('Service exited; inspect logs in ' + str(work))
            try:
                with opener.open(url, timeout=2) as response:
                    return json.load(response)
            except OSError:
                time.sleep(.25)
        raise RuntimeError('Service did not become ready: ' + url)

    def passed(name):
        checks.append(name)
        print('PASS:', name, flush=True)

    def query(text, **filters):
        return guest.call('/api/items?' + urlencode({'q': text, 'pageSize': 50, **filters}))

    def identities(response):
        return {row['id'] for row in response['items']}

    def signature(response):
        return [(row['id'], row['score'], row['itemScore'], row.get('semantic_score')) for row in response['items']]

    error = None
    try:
        model = launch([sys.executable, '-m', 'uvicorn', 'ai.service:app', '--host', '127.0.0.1',
                        '--port', str(args.ai_port)], 'gte')
        health = wait(ai + '/health', model)
        assert health['model'] == 'thenlper/gte-base-zh' and health['dimension'] == 768, health
        server = launch([args.java, '-Dfile.encoding=UTF-8', f'-Dapp.data={work / "data"}',
                         f'-Dapp.port={args.port}', f'-Dapp.ai={ai}', '-cp',
                         str(jar) + os.pathsep + str(runtime / 'target/dependency/*'),
                         'cn.campus.lostfound.Server'], 'server')
        wait(base + '/api/session', server)
        guest = Client(base)
        admin = Client(base)
        admin.login('admin', '123456')
        owner = Client(base)
        owner.call('/api/register', {'username': 'field_verify', 'display_name': '隔离检索验收',
                                    'password': 'VerifyOnly123!'})
        owner.login('field_verify', 'VerifyOnly123!')
        fixtures = [
            ('黑色充电宝', '数码电子', '食堂'), ('黑色耳机充电仓', '数码电子', '图书馆'),
            ('白色电源适配器', '数码电子', '图书馆'), ('校园一卡通', '证件卡片', '食堂'),
            ('银色金属U盘', '数码电子', '食堂'), ('黑色折叠伞', '雨伞', '图书馆'),
            ('无线耳机左耳单只', '数码电子', '图书馆'), ('四级准考证', '证件卡片', '食堂'),
        ]
        identifiers = []
        for title, category, location in fixtures:
            item = owner.call('/api/items', {
                'type': 'FOUND', 'title': title, 'category': category, 'location': location,
                'description': '虚构验收物品，公开描述保留展示。', 'event_date': '2026-12-01',
                'contact': '仅本机测试', 'hidden_features': 'field-verification-only', 'images': []})
            identifiers.append(item['id'])
            admin.call(f'/api/admin/items/{item["id"]}/review', {'approve': True, 'reason': '隔离验收'})
        passed('Real MySQL publication/review and local GTE health are connected')
        for text, index in [('充电宝', 0), ('充电头', 2), ('饭卡', 3), ('校园卡', 3), ('随身碟', 4), ('耳塞', 6)]:
            response = query(text)
            assert response['mode'] == 'hybrid' and response['minScore'] == 36
            assert identifiers[index] in identities(response), (text, response)
        passed('Six short names/aliases are retrieved through the real hybrid endpoint')
        assert identifiers[1] not in identities(query('充电宝'))
        for text in ('U盘转接头', '右耳耳机', '六级准考证'):
            assert not identities(query(text)), (text, query(text))
        passed('Whole objects/accessories, left/right ear and exam-grade conflicts are excluded')
        before = query('充电宝')
        with closing(connect(config=args.config)) as connection:
            connection.execute('UPDATE items SET description=? WHERE id=?',
                               ('橙色篮球，手机和电脑，起球的毛衣。', identifiers[0]))
            connection.commit()
        after = query('充电宝')
        assert signature(before) == signature(after)
        assert next(row for row in after['items'] if row['id'] == identifiers[0])['description'].startswith('橙色篮球')
        passed('Changing the displayed description preserves ranking and semantic scores')
        contextual = query('2026-12-01在图书馆丢的充电宝')
        with closing(connect(config=args.config)) as connection:
            connection.execute('UPDATE items SET location=?,event_date=? WHERE id=?',
                               ('图书馆', '2026-12-01', identifiers[0]))
            connection.commit()
        moved = query('2026-12-01在图书馆丢的充电宝')
        assert identities(contextual) == identities(moved) == {identifiers[0]}
        assert contextual['items'][0]['itemScore'] == moved['items'][0]['itemScore']
        assert moved['items'][0]['score'] > contextual['items'][0]['score']
        passed('Location changes only rerank qualified objects and cannot recall the charging case')
        assert not identities(query('充电宝', location='宿舍'))
        assert not identities(query('充电宝', **{'from': '2026-12-02'}))
        assert query('充电宝', page=2, pageSize=1)['items'] == []
        assert query('')['minScore'] is None
        passed('Explicit filters, filtered pagination and empty browsing remain correct')
        model.terminate()
        model.wait(timeout=30)
        fallback = query('随身碟')
        assert fallback['mode'] == 'keyword' and identifiers[4] in identities(fallback)
        passed('Stopping GTE keeps alias retrieval available in keyword mode')
    except BaseException as exception:
        error = repr(exception)
        raise
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=30)
        report = {'date': datetime.now().isoformat(timespec='seconds'), 'database': 'MySQL test only',
                  'model': 'thenlper/gte-base-zh', 'checks': checks, 'count': len(checks),
                  'error': error, 'services_stopped': all(process.poll() is not None for process in processes),
                  'scope': 'Real HTTP/MySQL/local GTE functional checks; synthetic fixtures, no visual or accuracy certification.'}
        (work / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('Report:', work / 'report.json', flush=True)


if __name__ == '__main__':
    main()
