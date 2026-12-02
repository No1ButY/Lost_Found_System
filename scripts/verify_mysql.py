from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3

import pymysql

from migrate_sqlite_to_mysql import migrate
from mysql_database import ROOT, TABLES, backup, connect, reset_test_database, restore, writable_columns
from reset_admin import reset_admin
from seed_demo import sample_png


def main():
    parser = argparse.ArgumentParser(description='Verify MySQL migration, constraints, backups and recovery on isolated copies.')
    parser.add_argument('--config', type=Path, default=ROOT / 'data/database-test.json')
    parser.add_argument('--source-sqlite', type=Path, default=ROOT / 'data/lostfound.db', help='Read-only SQLite migration source; use its archived location after local housekeeping.')
    args = parser.parse_args()
    source_database = args.source_sqlite.resolve(strict=True)
    work = ROOT / 'target' / ('mysql-verification-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    source_data = work / 'source'
    destination = work / 'destination'
    source_data.mkdir(parents=True)
    destination.mkdir()
    original_hash = hashlib.sha256(source_database.read_bytes()).hexdigest()
    checks = []

    def passed(name):
        checks.append(name)
        print('PASS:', name, flush=True)

    with closing(sqlite3.connect(source_database.resolve().as_uri() + '?mode=ro', uri=True)) as original:
        with closing(sqlite3.connect(source_data / 'lostfound.db')) as snapshot:
            original.backup(snapshot)
    with closing(sqlite3.connect(source_data / 'lostfound.db')) as fixture:
        owner = fixture.execute("SELECT id FROM users WHERE status='ACTIVE' ORDER BY id LIMIT 1").fetchone()[0]
        for folder, kind in [('uploads', 'PUBLIC'), ('proofs', 'PROOF')]:
            name = 'mysql-fixture-' + kind.lower() + '.png'
            (source_data / folder).mkdir()
            (source_data / folder / name).write_bytes(sample_png())
            fixture.execute('INSERT INTO attachments(owner_id,stored_name,mime,kind,created_at) VALUES(?,?,?,?,?)', (owner, name, 'image/png', kind, '2026-12-02T00:00:00Z'))
        fixture.commit()
    (source_data / 'admin-credentials.txt').write_text('Isolated credential preservation sentinel.', encoding='utf-8')
    reset_test_database(args.config)
    result = migrate(source_data, destination, args.config)
    with closing(connect(config=args.config)) as target, closing(sqlite3.connect(source_data / 'lostfound.db')) as source:
        source.row_factory = sqlite3.Row
        for table in TABLES:
            columns = writable_columns(target, table)
            actual = list(target.execute('SELECT ' + ','.join('`' + column + '`' for column in columns) + ' FROM `' + table + '` ORDER BY ' + ('item_id,attachment_id' if table == 'item_images' else 'id')).fetchall())
            expected = [dict(row) for row in source.execute('SELECT ' + ','.join(columns) + ' FROM ' + table + ' ORDER BY ' + ('item_id,attachment_id' if table == 'item_images' else 'id'))]
            assert actual == expected, table
        passed('all seven tables preserve IDs, password hashes, states, timestamps and relationships')
        assert len(result['files']) == 2
        for entry in result['files']:
            path = destination / entry['folder'] / entry['name']
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
        assert (destination / 'admin-credentials.txt').read_bytes() == (source_data / 'admin-credentials.txt').read_bytes()
        passed('public and private attachment hashes and administrator credential file are preserved')
        try:
            migrate(source_data, destination, args.config)
        except RuntimeError as error:
            assert 'must be empty' in str(error)
        else:
            raise AssertionError('Nonempty migration target was accepted')
        passed('repeated migration rejects a populated target without overwriting records')
        document = backup(target, work / 'mysql-backup.json')
        owner = target.execute("SELECT id FROM users WHERE status='ACTIVE' ORDER BY id LIMIT 1").fetchone()['id']
        item = target.execute("INSERT INTO items(owner_id,type,title,category,description,location,event_date,contact,status,created_at,updated_at) VALUES(?,'FOUND','constraint fixture','other','constraint verification','test','2026-12-01','test','OPEN','2026-12-02','2026-12-02')", (owner,)).lastrowid
        claimant = target.execute('SELECT id FROM users WHERE id!=? ORDER BY id LIMIT 1', (owner,)).fetchone()['id']
        target.execute("INSERT INTO claims(item_id,applicant_id,proof,status,created_at,updated_at) VALUES(?,?,?,'PENDING','2026-12-02','2026-12-02')", (item, claimant, 'constraint fixture'))
        try:
            target.execute("INSERT INTO claims(item_id,applicant_id,proof,status,created_at,updated_at) VALUES(?,?,?,'PENDING','2026-12-02','2026-12-02')", (item, claimant, 'duplicate fixture'))
        except pymysql.IntegrityError:
            pass
        else:
            raise AssertionError('Duplicate active application was accepted')
        target.execute("UPDATE claims SET status='APPROVED' WHERE item_id=?", (item,))
        try:
            target.execute("INSERT INTO claims(item_id,applicant_id,proof,status,created_at,updated_at) VALUES(?,?,?,'APPROVED','2026-12-02','2026-12-02')", (item, owner, 'second winner'))
        except pymysql.IntegrityError:
            pass
        else:
            raise AssertionError('Two winners were accepted')
        target.rollback()
        passed('generated unique indexes reject duplicate active applications and multiple winners')
        reset_test_database(args.config)
        restore(target, document)
        restored = backup(target, work / 'mysql-restored.json')
        assert restored['tables'] == document['tables']
        passed('consistent MySQL backup restores every stored field into an empty database')
        config_copy = destination / 'database.json'
        config_copy.write_bytes(args.config.read_bytes())
        before = target.execute("SELECT id,session_version FROM users WHERE username='admin'").fetchone()
        reset_backup = reset_admin(destination)
        after = target.execute("SELECT id,session_version FROM users WHERE username='admin'").fetchone()
        target.rollback()
        assert before['id'] == after['id'] and after['session_version'] == before['session_version'] + 1
        assert (reset_backup / 'mysql-backup.json').is_file()
        passed('explicit administrator reset creates a backup and revokes existing sessions in the isolated database')
    assert hashlib.sha256(source_database.read_bytes()).hexdigest() == original_hash
    passed('original development SQLite database remains byte-for-byte unchanged')
    report = {'date': datetime.now().isoformat(timespec='seconds'), 'database': 'MySQL', 'checks': checks, 'count': len(checks), 'work': work.relative_to(ROOT).as_posix(), 'original_sqlite_unchanged': True, 'services_started': False}
    (ROOT / 'docs/MySQL迁移验收.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('VERIFIED:', len(checks), 'checks')


if __name__ == '__main__':
    main()
