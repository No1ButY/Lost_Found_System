from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import hashlib
import os
from pathlib import Path
import re

import pymysql

ROOT = Path(__file__).resolve().parents[1]
TABLES = ('users', 'items', 'attachments', 'item_images', 'claims', 'notifications', 'audit_logs')
ENVIRONMENT_KEYS = ('host', 'port', 'database', 'username', 'password', 'ssl_mode')


def settings(data=None, config=None):
    path = Path(config or os.environ.get('LOSTFOUND_DB_CONFIG') or Path(data or ROOT / 'data') / 'database.json')
    values = json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    for key in ENVIRONMENT_KEYS:
        if 'LOSTFOUND_DB_' + key.upper() in os.environ:
            values[key] = os.environ['LOSTFOUND_DB_' + key.upper()]
    values.setdefault('host', '127.0.0.1')
    values.setdefault('port', 3306)
    values.setdefault('database', 'lost_found')
    values.setdefault('ssl_mode', 'REQUIRED')
    if not values.get('username'):
        raise RuntimeError('MySQL is not configured; set data/database.json or LOSTFOUND_DB_CONFIG.')
    if not re.fullmatch(r'[A-Za-z0-9_]{1,64}', values['database']):
        raise RuntimeError('Invalid MySQL database name.')
    return values


class Connection:
    def __init__(self, values):
        mode = values.get('ssl_mode', 'REQUIRED').upper()
        local = values['host'] in ('localhost', '127.0.0.1', '::1')
        if mode not in ('DISABLED', 'REQUIRED', 'VERIFY_CA', 'VERIFY_IDENTITY'):
            raise RuntimeError('Use DISABLED, REQUIRED, VERIFY_CA or VERIFY_IDENTITY for MySQL TLS.')
        if not local and mode == 'DISABLED':
            raise RuntimeError('Remote MySQL connections require TLS.')
        self.values = values
        self.raw = pymysql.connect(host=values['host'], port=int(values['port']),
            user=values['username'], password=values.get('password', ''), database=values['database'],
            charset='utf8mb4', autocommit=False, cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=5, read_timeout=30, write_timeout=30,
            ssl_disabled=mode == 'DISABLED', ssl={'check_hostname': False, 'verify_mode': False} if mode != 'DISABLED' else None,
            ssl_verify_cert=mode in ('VERIFY_CA', 'VERIFY_IDENTITY'), ssl_verify_identity=mode == 'VERIFY_IDENTITY')
        with self.raw.cursor() as cursor:
            cursor.execute('SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED')
        if mode != 'DISABLED':
            with self.raw.cursor() as cursor:
                cursor.execute("SHOW STATUS LIKE 'Ssl_cipher'")
                if not cursor.fetchone()['Value']:
                    self.raw.close()
                    raise RuntimeError('MySQL did not establish the required TLS connection.')

    def execute(self, sql, parameters=None):
        cursor = self.raw.cursor()
        cursor.execute(sql.replace('?', '%s'), parameters)
        return cursor

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()


def connect(data=None, config=None):
    return Connection(settings(data, config))


def initialize(connection):
    schema = (ROOT / 'src/main/resources/schema.sql').read_text(encoding='utf-8')
    for statement in schema.split(';'):
        if statement.strip():
            connection.execute(statement)
    connection.commit()


def reset_test_database(config):
    values = settings(config=config)
    if not values['database'].startswith('lostfound_test_'):
        raise RuntimeError('Only a database named lostfound_test_* can be reset for verification.')
    connection = Connection(values)
    try:
        for table in reversed(TABLES):
            connection.execute('DROP TABLE IF EXISTS `' + table + '`')
        initialize(connection)
    finally:
        connection.close()


def writable_columns(connection, table):
    if table not in TABLES:
        raise RuntimeError('Unknown application table.')
    rows = connection.execute('SELECT COLUMN_NAME, EXTRA FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=? ORDER BY ORDINAL_POSITION', (table,)).fetchall()
    return [row['COLUMN_NAME'] for row in rows if 'GENERATED' not in row['EXTRA']]


def backup(connection, destination):
    connection.rollback()
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
    connection.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
    document = {'format': 'lost-found-mysql-v1', 'created_at': datetime.now(timezone.utc).isoformat(), 'tables': {}}
    try:
        for table in TABLES:
            columns = writable_columns(connection, table)
            rows = connection.execute('SELECT ' + ','.join('`' + column + '`' for column in columns) + ' FROM `' + table + '` ORDER BY ' + ('item_id,attachment_id' if table == 'item_images' else 'id')).fetchall()
            document['tables'][table] = {'columns': columns, 'rows': rows}
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('x', encoding='utf-8') as stream:
            json.dump(document, stream, ensure_ascii=False, indent=2)
        return document
    finally:
        connection.rollback()


def restore(connection, document):
    if document.get('format') != 'lost-found-mysql-v1' or set(document.get('tables', {})) != set(TABLES):
        raise RuntimeError('Invalid MySQL application backup.')
    for table in TABLES:
        if connection.execute('SELECT COUNT(*) AS total FROM `' + table + '`').fetchone()['total']:
            raise RuntimeError('Restore requires an empty target database; existing records were preserved.')
    try:
        for table in TABLES:
            contents = document['tables'][table]
            columns = contents['columns']
            if columns != writable_columns(connection, table):
                raise RuntimeError('Backup schema does not match: ' + table)
            sql = 'INSERT INTO `' + table + '` (' + ','.join('`' + column + '`' for column in columns) + ') VALUES (' + ','.join('?' for _ in columns) + ')'
            for row in contents['rows']:
                connection.execute(sql, tuple(row[column] for column in columns))
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


@contextmanager
def maintenance(connection):
    name = 'lostfound-' + hashlib.sha256(connection.values['database'].encode()).hexdigest()[:40]
    if connection.execute('SELECT GET_LOCK(?, 10) AS acquired', (name,)).fetchone()['acquired'] != 1:
        raise RuntimeError('Another database maintenance operation is running.')
    try:
        yield connection
    finally:
        connection.rollback()
        connection.execute('SELECT RELEASE_LOCK(?)', (name,))
