import argparse
from contextlib import closing
from getpass import getpass
import json
import os
from pathlib import Path
import re
import sys

import pymysql

from configure_mysql import provision
from mysql_database import ROOT, connect, settings


def check_configuration(path, test=False):
    values = settings(config=path)
    if test and not values['database'].startswith('lostfound_test_'):
        raise RuntimeError('测试库名称必须以 lostfound_test_ 开头，不能使用业务库。')
    with closing(connect(config=path)) as connection:
        version = connection.execute('SELECT VERSION() AS version').fetchone()['version']
        numbers = re.match(r'^(\d+)\.(\d+)\.(\d+)', version)
        if 'MariaDB' in version or not numbers or tuple(map(int, numbers.groups())) < (8, 0, 16):
            raise RuntimeError('需要 MySQL 8.0.16 或更高版本。')
    return values


def prompt_admin(existing=None):
    if existing and existing['host'] not in ('localhost', '127.0.0.1'):
        raise RuntimeError('远程数据库请自行准备独立测试库配置；自动建库仅支持本机 MySQL。')
    if not sys.stdin.isatty():
        raise RuntimeError('请在本机交互窗口运行部署入口，以隐藏方式输入管理员密码。')
    print('请确认 MySQL 已安装并启动。管理员密码仅在此窗口隐藏输入，不保存。')
    host = existing['host'] if existing else input('MySQL 地址 [127.0.0.1]：').strip() or '127.0.0.1'
    if host not in ('localhost', '127.0.0.1'):
        raise RuntimeError('自动建库仅支持本机 MySQL；远程连接请手工准备配置。')
    port_text = str(existing['port']) if existing else input('MySQL 端口 [3306]：').strip() or '3306'
    if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
        raise RuntimeError('MySQL 端口必须为 1～65535。')
    username = input('MySQL 管理员账号 [root]：').strip() or 'root'
    password = getpass('MySQL 管理员密码（输入时不显示）：')
    return {'host': host, 'port': int(port_text), 'username': username, 'password': password}


def prepare(data_directory, database='lost_found', skip_tests=False):
    overrides = [key for key in os.environ if key.startswith('LOSTFOUND_DB_') or key == 'LOSTFOUND_TEST_DB_CONFIG']
    if overrides:
        raise RuntimeError('请先移除数据库环境变量覆盖，使用 data 中的配置部署。')
    data_directory = Path(data_directory)
    application_path = data_directory / 'database.json'
    test_path = data_directory / 'database-test.json'
    existing = None
    if application_path.is_file():
        existing = check_configuration(application_path)
        print('业务库连接正常，保留现有配置及记录。')
    elif application_path.exists() or test_path.exists():
        raise RuntimeError('数据库配置不完整，请恢复 database.json；现有文件未覆盖。')
    else:
        provision(prompt_admin(), data_directory, database)
        existing = check_configuration(application_path)
        print('空业务库、独立测试库及专用账号已准备。')
    if not skip_tests:
        if not test_path.exists():
            print('缺少独立测试库，将仅为构建测试补建，不更改业务库。')
            provision(prompt_admin(existing), data_directory)
        test_values = check_configuration(test_path, test=True)
        if test_values['database'].lower() == existing['database'].lower():
            raise RuntimeError('业务库与测试库必须使用不同名称，已停止部署。')
        print('独立测试库连接正常。')
    return {'application_checked': True, 'test_checked': not skip_tests}


def main():
    parser = argparse.ArgumentParser(description='Interactively prepare source MySQL connections without saving administrator credentials.')
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--database', default='lost_found')
    parser.add_argument('--skip-tests', action='store_true')
    args = parser.parse_args()
    try:
        prepare(args.data_dir, args.database, args.skip_tests)
    except pymysql.MySQLError as failure:
        code = failure.args[0] if failure.args and isinstance(failure.args[0], int) else 'unknown'
        print(f'MySQL 连接或配置失败（错误码 {code}）。检查服务、地址、端口、账号、密码与权限；修正后可重新部署。', file=sys.stderr)
        return 1
    except (RuntimeError, ValueError, OSError) as failure:
        print('数据库准备未完成：' + str(failure), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('已取消数据库配置。', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
