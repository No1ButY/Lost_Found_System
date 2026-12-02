import argparse
import json
from pathlib import Path
import re
import secrets

import pymysql

from mysql_database import ROOT


def configure(admin_config, data_directory, database):
    admin = json.loads(Path(admin_config).read_text(encoding='utf-8-sig'))
    return provision(admin, data_directory, database)


def provision(admin, data_directory, database=None):
    if database is not None and not re.fullmatch(r'[A-Za-z0-9_]{1,48}', database):
        raise RuntimeError('Invalid database name.')
    data_directory = Path(data_directory).resolve()
    paths = [data_directory / 'database-test.json']
    if database is not None:
        paths.insert(0, data_directory / 'database.json')
    elif not (data_directory / 'database.json').is_file():
        raise RuntimeError('Create the application configuration before adding a test database.')
    if any(path.exists() for path in paths):
        raise RuntimeError('Database configuration already exists; it was not overwritten.')
    if admin['host'] not in ('127.0.0.1', 'localhost'):
        raise RuntimeError('This setup helper only provisions a local MySQL server.')
    account = 'lostfound_' + secrets.token_hex(4)
    password = secrets.token_urlsafe(32)
    test_database = 'lostfound_test_' + secrets.token_hex(6)
    connection = pymysql.connect(host=admin['host'], port=int(admin['port']), user=admin['username'], password=admin['password'], autocommit=True,
                                 connect_timeout=5, read_timeout=30, write_timeout=30)
    test_created = False
    account_created = False
    written_paths = []
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT VERSION()')
            version = cursor.fetchone()[0]
            if 'MariaDB' in version or tuple(int(part) for part in version.split('-')[0].split('.')[:3]) < (8, 0, 16):
                raise RuntimeError('MySQL 8.0.16 or newer is required.')
            if database is not None:
                cursor.execute('SELECT TABLE_NAME FROM information_schema.TABLES WHERE LOWER(TABLE_SCHEMA)=LOWER(%s)', (database,))
                if cursor.fetchall():
                    raise RuntimeError('The requested database contains tables; no existing database was changed.')
                cursor.execute('CREATE DATABASE IF NOT EXISTS `' + database + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
            cursor.execute('CREATE DATABASE `' + test_database + '` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin')
            test_created = True
            cursor.execute('CREATE USER %s@%s IDENTIFIED BY %s', (account, 'localhost', password))
            account_created = True
            names = [database, test_database] if database is not None else [test_database]
            for name in names:
                privileges = 'SELECT,INSERT,UPDATE,DELETE,CREATE,ALTER,INDEX,REFERENCES' + (',DROP' if name == test_database else '')
                cursor.execute('GRANT ' + privileges + ' ON `' + name + '`.* TO %s@%s', (account, 'localhost'))
        data_directory.mkdir(parents=True, exist_ok=True)
        for name, path in zip(names, paths):
            values = {'host': admin['host'], 'port': int(admin['port']), 'database': name, 'username': account, 'password': password, 'ssl_mode': 'DISABLED'}
            with path.open('x', encoding='utf-8') as stream:
                written_paths.append(path)
                json.dump(values, stream, ensure_ascii=False, indent=2)
        return {'server': version, 'database': database, 'test_database': test_database, 'username': account, 'password_printed': False}
    except BaseException:
        for path in written_paths:
            path.unlink(missing_ok=True)
        with connection.cursor() as cursor:
            if account_created:
                cursor.execute('DROP USER IF EXISTS %s@%s', (account, 'localhost'))
            if test_created:
                cursor.execute('DROP DATABASE IF EXISTS `' + test_database + '`')
        raise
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
