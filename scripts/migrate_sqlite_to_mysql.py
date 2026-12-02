from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

from mysql_database import ROOT, TABLES, connect, initialize, maintenance, writable_columns


def migrate(source_data, destination_data, config=None):
    source_data = Path(source_data).resolve(strict=True)
    destination_data = Path(destination_data).resolve()
    database = source_data / 'lostfound.db'
    if not database.is_file():
        raise RuntimeError('Source SQLite database does not exist.')
    destination_data.mkdir(parents=True, exist_ok=True)
    backup_directory = destination_data / 'backups' / ('before-mysql-migration-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    backup_directory.mkdir(parents=True, exist_ok=False)
    copied = []
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as original:
        with closing(sqlite3.connect(backup_directory / 'lostfound.db')) as snapshot:
            original.backup(snapshot)
    with closing(sqlite3.connect((backup_directory / 'lostfound.db').as_uri() + '?mode=ro', uri=True)) as source, closing(connect(destination_data, config)) as target, maintenance(target):
        source.row_factory = sqlite3.Row
        if source.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or source.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Source SQLite integrity check failed; nothing was migrated.')
        initialize(target)
        for table in TABLES:
            if target.execute('SELECT COUNT(*) AS total FROM `' + table + '`').fetchone()['total']:
                raise RuntimeError('MySQL target must be empty. Existing data was preserved; use a new database before first startup.')
        report = {'database': 'mysql', 'tables': {}, 'source_backup': str(backup_directory / 'lostfound.db'), 'files': []}
        try:
            for table in TABLES:
                available = {row[1] for row in source.execute('PRAGMA table_info(' + table + ')')}
                columns = [column for column in writable_columns(target, table) if column in available]
                sql = 'INSERT INTO `' + table + '` (' + ','.join('`' + column + '`' for column in columns) + ') VALUES (' + ','.join('?' for _ in columns) + ')'
                count = 0
                for row in source.execute('SELECT * FROM ' + table):
                    target.execute(sql, tuple(row[column] for column in columns))
                    count += 1
                actual = target.execute('SELECT COUNT(*) AS total FROM `' + table + '`').fetchone()['total']
                if actual != count:
                    raise RuntimeError('Migration row count mismatch: ' + table)
                report['tables'][table] = count
            for row in target.execute('SELECT stored_name,kind FROM attachments').fetchall():
                name = row['stored_name']
                if Path(name).name != name or '/' in name or '\\' in name:
                    raise RuntimeError('Unsafe attachment filename in source database.')
                folder = 'uploads' if row['kind'] == 'PUBLIC' else 'proofs'
                original_file = source_data / folder / name
                if not original_file.is_file():
                    raise RuntimeError('Missing source attachment: ' + name)
                destination = destination_data / folder / name
                if source_data != destination_data:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    if destination.exists():
                        raise RuntimeError('Destination attachment exists; nothing was overwritten: ' + name)
                    shutil.copy2(original_file, destination)
                    copied.append(destination)
                digest = hashlib.sha256(original_file.read_bytes()).hexdigest()
                if hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                    raise RuntimeError('Attachment copy verification failed: ' + name)
                report['files'].append({'name': name, 'folder': folder, 'sha256': digest})
            credentials = source_data / 'admin-credentials.txt'
            if credentials.is_file():
                shutil.copy2(credentials, backup_directory / credentials.name)
                destination = destination_data / credentials.name
                if source_data != destination_data and not destination.exists():
                    shutil.copy2(credentials, destination)
                    copied.append(destination)
            target.commit()
        except BaseException:
            target.rollback()
            for path in copied:
                path.unlink(missing_ok=True)
            raise
    (backup_directory / 'migration-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description='Migrate a stopped SQLite application to an empty MySQL database, preserving IDs, passwords and attachments.')
    parser.add_argument('--source-data', required=True, type=Path)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--config', type=Path)
    args = parser.parse_args()
    report = migrate(args.source_data, args.data_dir, args.config)
    print(json.dumps({'migrated': True, 'tables': report['tables'], 'attachments': len(report['files'])}))


if __name__ == '__main__':
    main()
