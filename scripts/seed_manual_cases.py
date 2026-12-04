"""Append image-backed fictional cases; never reset existing accounts or business states."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import secrets
import struct
import uuid

from mysql_database import ROOT, backup, connect, maintenance
from seed_demo import password_hash

FIXTURES = ROOT / 'fixtures/manual-cases'
ACTION = 'MANUAL_IMAGE_SEED_20261204_V1'
ACCOUNTS = {'finder': ('manual_photo_finder', '带图手测·拾物者'),
            'owner': ('manual_photo_owner', '带图手测·失主')}


def load_fixtures():
    fixture = json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8-sig'))
    images = json.loads((FIXTURES / 'images.json').read_text(encoding='utf-8-sig'))
    expected = {entry['path']: entry for entry in images}
    keys = [item['key'] for item in fixture['items']]
    if len(keys) != len(set(keys)) or len(keys) != 52:
        raise RuntimeError('Invalid or duplicate fixture keys.')
    for item in fixture['items']:
        for relative in item['images']:
            path = (FIXTURES / relative).resolve()
            if not path.is_relative_to(FIXTURES.resolve()) or relative not in expected:
                raise RuntimeError('Unexpected image path.')
            content = path.read_bytes()
            entry = expected[relative]
            if (content[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', content[16:24]) != (960, 600)
                    or len(content) != entry['bytes'] or hashlib.sha256(content).hexdigest() != entry['sha256']):
                raise RuntimeError('Image validation failed: ' + relative)
    return fixture


def write_inventory(directory, manifest):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'manual-photo-fixtures.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    credential_path = directory / 'manual-photo-credentials.json'
    if credential_path.is_file():
        credentials = json.loads(credential_path.read_text(encoding='utf-8'))
        account_lines = ['# 带图手测账号（仅本机，禁止上传）', '',
                         '这是新增虚构练习账号的初始密码。你在页面改过密码后请使用新密码，重复准备不会重置。', '',
                         '| 角色 | 用户名 | 初始密码 |', '| --- | --- | --- |']
        for role, label in [('finder', '拾物发布者'), ('owner', '失主')]:
            account = credentials[role]
            account_lines.append(f"| {label} | `{account['username']}` | `{account['password']}` |")
        account_lines += ['', '管理员沿用原账号密码。图片和操作清单见项目 fixtures/manual-cases/README.md。', '']
        (directory / '带图手测账号.md').write_text('\n'.join(account_lines), encoding='utf-8')
    lines = ['# 带图手测本机数据清单', '', '仅本机保留，禁止上传。账号初始密码见同目录 manual-photo-credentials.json。',
             '原有账号、密码、物品、申请均保留。重复导入不会恢复你手动修改的状态。', '',
             '首页直接可见 48 条新增样本；其余为待审核、驳回、关闭、已找回各 1 条。', '',
             '| 样本 | 物品 ID | 标题 | 类型 | 初始状态 | 图片 ID |', '| --- | --- | --- | --- | --- | --- |']
    for item in manifest['items']:
        image_ids = ','.join(map(str, item['images']))
        lines.append(f"| {item['key']} | {item['id']} | {item['title']} | {item['type']} | {item['status']} | {image_ids} |")
    lines += ['', '公开手测步骤与图片总览：fixtures/manual-cases/README.md、fixtures/manual-cases/带图手测清单.md。',
              '隐藏核验标记仅用于虚构业务练习，普通游客页面不应展示。', '']
    (directory / '带图手测数据.md').write_text('\n'.join(lines), encoding='utf-8')


def seed(directory, config=None, backup_directory=None):
    directory = Path(directory).resolve()
    fixture = load_fixtures()
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup_directory = Path(backup_directory or ROOT / '闲置文件和备份' / '25-带图手测数据-20261204' / '仅本机私密数据库备份')
    directory.mkdir(parents=True, exist_ok=True)
    with closing(connect(directory, config)) as connection, maintenance(connection):
        existing = connection.execute('SELECT reason FROM audit_logs WHERE action=? ORDER BY id LIMIT 1', (ACTION,)).fetchone()
        if existing:
            manifest = json.loads(existing['reason'])
            write_inventory(directory, manifest)
            return manifest, False
        for username, _ in ACCOUNTS.values():
            if connection.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone():
                raise RuntimeError('测试用户名已被使用，未覆盖原账号：' + username)
        backup_path = backup_directory / ('before-manual-photos-' + stamp + '.json')
        backup(connection, backup_path)
        timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        today = datetime.now(timezone(timedelta(hours=8))).date()
        manifest = {'version': 1, 'marker': ACTION, 'created_at': timestamp, 'backup': str(backup_path), 'accounts': [], 'items': []}
        credential_path = directory / 'manual-photo-credentials.json'
        if credential_path.exists():
            raise RuntimeError('存在旧手测凭据但未发现导入记录，未重置密码。请先核对该文件。')
        credentials = {role: {'username': name, 'password': secrets.token_urlsafe(15)} for role, (name, _) in ACCOUNTS.items()}
        with credential_path.open('x', encoding='utf-8') as stream:
            json.dump(credentials, stream, ensure_ascii=False, indent=2)
        created_files = []
        committed = False
        try:
            connection.execute('START TRANSACTION')
            owners = {}
            for role, (username, display_name) in ACCOUNTS.items():
                cursor = connection.execute("INSERT INTO users(username,display_name,password_hash,role,status,created_at) VALUES(?,?,?,'USER','ACTIVE',?)",
                    (username, display_name, password_hash(credentials[role]['password']), timestamp))
                owners[role] = cursor.lastrowid
                manifest['accounts'].append({'id': cursor.lastrowid, 'username': username, 'role': role})
            uploads = directory / 'uploads'
            uploads.mkdir(parents=True, exist_ok=True)
            for case in fixture['items']:
                owner = owners[case['owner']]
                title = '【图测】' + case['title']
                date = str(today - timedelta(days=case['days_ago']))
                cursor = connection.execute('INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,hidden_features,status,review_note,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (owner, case['type'], title, case['category'], case['description'] + ' 图片为虚构物品示意图，仅供手动测试。', case['location'], date,
                     '虚构手测，请通过站内流程联系', '图测核验-' + case['key'], case['status'], '请补充准确拾取位置' if case['status'] == 'REJECTED' else '', timestamp, timestamp))
                record = {name: case[name] for name in ('key', 'type', 'status', 'location', 'owner')}
                record.update(id=cursor.lastrowid, title=title, event_date=date, images=[])
                for relative in case['images']:
                    stored_name = str(uuid.uuid4()) + '.png'
                    destination = uploads / stored_name
                    with destination.open('xb') as stream:
                        created_files.append(destination)
                        stream.write((FIXTURES / relative).read_bytes())
                    cursor = connection.execute("INSERT INTO attachments(owner_id,stored_name,mime,kind,created_at) VALUES(?,?,'image/png','PUBLIC',?)", (owner, stored_name, timestamp))
                    attachment = cursor.lastrowid
                    connection.execute('INSERT INTO item_images(item_id,attachment_id) VALUES(?,?)', (record['id'], attachment))
                    record['images'].append(attachment)
                manifest['items'].append(record)
            connection.execute("INSERT INTO audit_logs(actor_id,action,target_type,target_id,reason,created_at) VALUES(?,?,'manual-fixtures',0,?,?)",
                (owners['finder'], ACTION, json.dumps(manifest, ensure_ascii=False), timestamp))
            connection.commit()
            committed = True
        except BaseException:
            connection.rollback()
            if not committed:
                for path in created_files:
                    path.unlink(missing_ok=True)
                credential_path.unlink(missing_ok=True)
            raise
        write_inventory(directory, manifest)
        return manifest, True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--config', type=Path)
    parser.add_argument('--backup-dir', type=Path)
    args = parser.parse_args()
    result, created = seed(args.data_dir, args.config, args.backup_dir)
    print(('Added' if created else 'Already present; preserved manual changes:'), len(result['items']), 'image-backed cases.')
    print('Local inventory:', args.data_dir.resolve() / '带图手测数据.md')
