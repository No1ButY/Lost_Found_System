"""Verify the packaged Vue frontend and REST workflows using an isolated target directory."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
import urllib.request
from urllib.parse import urlencode
import zipfile

from verify_account_upgrade import Client
from mysql_database import reset_test_database

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18080)
    parser.add_argument('--ai', default='http://127.0.0.1:1')
    parser.add_argument('--java', default='java.exe')
    parser.add_argument('--db-config', type=Path, default=ROOT / 'data/database-test.json')
    args = parser.parse_args()
    reset_test_database(args.db_config)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', args.port))
    work = ROOT / 'target' / ('vue-verification-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    work.mkdir(parents=True, exist_ok=False)
    jar = ROOT / 'target/lost-found-1.0.0.jar'
    base = f'http://127.0.0.1:{args.port}'
    checks = []

    def passed(name):
        checks.append(name)
        print('PASS:', name, flush=True)

    with zipfile.ZipFile(jar) as archive:
        static = [name for name in archive.namelist() if name.startswith('static/') and not name.endswith('/')]
        assert 'static/index.html' in static
        assert 'static/app.js' not in static and 'static/style.css' not in static
        assert len(static) == 4, static
        mascot = [name for name in static if re.fullmatch(r'static/lucky-mascot-[\w-]+\.jpg', name)]
        assert len(mascot) == 1, static
    passed('JAR contains the Vue index, hashed JavaScript/CSS and small mascot image')
    env = os.environ.copy()
    for key in list(env):
        if key.startswith('LOSTFOUND_DB_'):
            env.pop(key)
    env['LOSTFOUND_DB_CONFIG'] = str(args.db_config.resolve())
    env.pop('LOSTFOUND_ADMIN_PASSWORD', None)
    with (work / 'server.log').open('wb') as log:
        process = subprocess.Popen([args.java, '-Dfile.encoding=UTF-8', f'-Dapp.data={work / "data"}',
                                    f'-Dapp.port={args.port}', f'-Dapp.ai={args.ai}', '-cp',
                                    str(jar) + os.pathsep + str(ROOT / 'target/dependency/*'),
                                    'cn.campus.lostfound.Server'], cwd=work, env=env,
                                   stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError('Isolated service exited; see ' + str(work / 'server.log'))
            try:
                guest = Client(base)
                break
            except OSError:
                time.sleep(.25)
        else:
            raise RuntimeError('Isolated service did not become ready')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(base, timeout=10) as response:
            html = response.read().decode('utf-8')
            csp = response.headers['Content-Security-Policy']
        assert '<div id="app"></div>' in html and 'type="module"' in html
        assert "script-src 'self'" in csp and "style-src 'self'" in csp
        assert 'unsafe-eval' not in csp and 'unsafe-inline' not in csp
        assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', html)
        assert len(assets) == 2, assets
        for asset in assets:
            with opener.open(base + asset) as response:
                assert response.status == 200 and response.read()
                expected = 'javascript' if asset.endswith('.js') else 'text/css'
                assert expected in response.headers['Content-Type'], response.headers
        passed('Real HTTP serves the Vue entry and both assets with correct MIME and strict CSP')
        with opener.open(base + '/assets/' + mascot[0].removeprefix('static/')) as response:
            assert response.status == 200 and response.headers['Content-Type'].startswith('image/jpeg')
            assert response.read().startswith(b'\xff\xd8')
        passed('Mascot JPEG is served from the same origin without relaxing CSP')
        admin = Client(base)
        assert admin.login('admin', '123456')['user']['role'] == 'ADMIN'
        accounts = []
        for index in range(3):
            client = Client(base)
            name = 'vue_verify_' + str(index)
            client.call('/api/register', {'username': name, 'display_name': 'Vue验收用户' + str(index), 'password': 'VerifyOnly123!'})
            client.login(name, 'VerifyOnly123!')
            accounts.append(client)
        owner, first, second = accounts
        passed('Default administrator and three registered accounts log in with real sessions/CSRF')
        created = owner.call('/api/items', {'type': 'FOUND', 'title': 'Vue验收黑色折叠伞', 'category': '雨伞',
                             'description': '图书馆二楼拾到黑色折叠雨伞，带挂绳', 'location': '图书馆',
                             'event_date': date.today().isoformat(), 'contact': '仅用于隔离验收的私密联系方式',
                             'hidden_features': '伞柄有蓝色标记', 'images': []})
        item_id = created['id']
        guest.call(f'/api/items/{item_id}', expected=404)
        admin.call(f'/api/admin/items/{item_id}/review', {'approve': True, 'reason': '隔离验收'})
        public = guest.call(f'/api/items/{item_id}')
        assert 'contact' not in public and 'hidden_features' not in public
        first.call(f'/api/items/{item_id}', method='DELETE', expected=403)
        first.call('/api/admin/users', expected=403)
        passed('Publication review and ownership/admin/privacy rules remain enforced')
        search = guest.call('/api/items?' + urlencode({'q': '图书馆黑色雨伞'}))
        assert item_id in [row['id'] for row in search['items']]
        if args.ai != 'http://127.0.0.1:1':
            assert search['mode'] == 'hybrid', search['mode']
        else:
            assert search['mode'] == 'keyword', search['mode']
        passed('Search returns the verified item in ' + search['mode'] + ' mode')
        claims = [client.call(f'/api/items/{item_id}/claims', {'proof': '伞柄上有蓝色标记，遗失在图书馆二楼'}) for client in (first, second)]
        admin.call(f'/api/admin/claims/{claims[0]["id"]}/approve', {'reason': '证明符合'})
        admin.call(f'/api/admin/claims/{claims[1]["id"]}/approve', {'reason': '不能重复批准'}, expected=409)
        assert first.call(f'/api/items/{item_id}')['contact'] == created['contact']
        assert 'contact' not in second.call(f'/api/items/{item_id}')
        admin.call(f'/api/admin/claims/{claims[0]["id"]}/complete', {'reason': '完成隔离验收'})
        assert first.call('/api/mine/claims')[0]['status'] == 'COMPLETED'
        assert second.call('/api/mine/claims')[0]['status'] == 'CANCELLED'
        passed('Multiple applicants, single handover, protected contact and final statuses work over HTTP')
        profile = owner.call('/api/account/profile')
        profile.update(display_name='Vue资料验收', phone='13800000000', default_address='图书馆二楼')
        saved = owner.call('/api/account/profile', profile, method='PUT')
        assert saved['default_address'] == '图书馆二楼'
        owner.call('/api/account/password', {'current_password': 'VerifyOnly123!', 'new_password': 'ChangedVerify123!', 'confirm_password': 'ChangedVerify123!'})
        owner.call('/api/account/profile', expected=401)
        owner.call('/api/session')
        owner.login('vue_verify_0', 'ChangedVerify123!')
        passed('Profile persistence, password update, revoked session and new-password login work over HTTP')
    finally:
        process.terminate()
        process.wait(timeout=30)
    report = {'version': '1.2.0', 'database': 'MySQL', 'date': datetime.now().isoformat(timespec='seconds'), 'work': work.relative_to(ROOT).as_posix(),
              'count': len(checks), 'checks': checks, 'service_stopped': True, 'search_mode': search['mode']}
    output = ROOT / 'docs/Vue迁移HTTP验收.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Report:', output)


if __name__ == '__main__':
    main()
