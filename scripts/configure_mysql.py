import argparse
import json
from pathlib import Path
import re
import secrets

import pymysql

from mysql_database import ROOT


def configure(admin_config, data_directory, database):
    if not re.fullmatch(r'[A-Za-z0-9_]{1,48}', database):
        raise RuntimeError('Invalid database name.')
    data_directory = Path(data_directory).resolve()
    paths = (data_directory / 'database.json', data_directory / 'database-test.json')
    if any(path.exists() for path in paths):
        raise RuntimeError('Database configuration already exists; it was not overwritten.')
    admin = json.loads(Path(admin_config).read_text(encoding='utf-8-sig'))
    if admin['host'] not in ('127.0.0.1', 'localhost'):
        raise RuntimeError('This setup helper only provisions a local MySQL server.')
    account = 'lostfound_' + secrets.token_hex(4)
    password = secrets.token_urlsafe(32)
    test_database = 'lostfound_test_' + secrets.token_hex(6)
    connection = pymysql.connect(host=admin['host'], port=int(admin['port']), user=admin['username'], password=admin['password'], autocommit=True)
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT VERSION()')
            version = cursor.fetchone()[0]
            if 'MariaDB' in version or tuple(int(part) for part in version.split('-')[0].split('.')[:3]) < (8, 0, 16):
                raise RuntimeError('MySQL 8.0.16 or newer is required.')
            cursor.execute('SELECT TABLE_NAME FROM information_schema.TABLES WHERE LOWER(TABLE_SCHEMA)=LOWER(%s)', (database,))
            if cursor.fetchall():
                raise RuntimeError('The requested database contains tables; no existing database was changed.')
            cursor.execute('CREATE DATABASE IF NOT EXISTS `' + database + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
            cursor.execute('CREATE DATABASE `' + test_database + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
            cursor.execute('CREATE USER %s@%s IDENTIFIED BY %s', (account, 'localhost', password))
            for name in (database, test_database):
                privileges = 'SELECT,INSERT,UPDATE,DELETE,CREATE,ALTER,INDEX,REFERENCES' + (',DROP' if name == test_database else '')
                cursor.execute('GRANT ' + privileges + ' ON `' + name + '`.* TO %s@%s', (account, 'localhost'))
        data_directory.mkdir(parents=True, exist_ok=True)
        for name, path in zip((database, test_database), paths):
            values = {'host': admin['host'], 'port': int(admin['port']), 'database': name, 'username': account, 'password': password, 'ssl_mode': 'DISABLED'}
            with path.open('x', encoding='utf-8') as stream:
                json.dump(values, stream, ensure_ascii=False, indent=2)
        return {'server': version, 'database': database, 'test_database': test_database, 'username': account, 'password_printed': False}
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description='Create an empty local MySQL application database, a separate test database and a dedicated account without changing root.')
    parser.add_argument('--admin-config', type=Path, required=True)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--database', default='lost_found')
    args = parser.parse_args()
    print(json.dumps(configure(args.admin_config, args.data_dir, args.database)))


if __name__ == '__main__':
    main()
