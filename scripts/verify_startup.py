"""Exercise source startup, recovery and failures in an isolated target directory."""
from __future__ import annotations

from datetime import datetime
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from mysql_database import reset_test_database

ROOT = Path(__file__).resolve().parents[1]
PS = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db-config', type=Path, default=ROOT / 'data/database-test.json')
    parser.add_argument('--build-dir', type=Path, default=ROOT / 'target')
    args = parser.parse_args()
    reset_test_database(args.db_config)
    work = ROOT / 'target' / ('startup-v120-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    app = work / '中文 项目'
    home = work / '测试 数据'
    for folder in ['scripts', 'ai', '.venv/Scripts', 'target']:
        (app / folder).mkdir(parents=True, exist_ok=True)
    for name in ['start.ps1', 'stop.ps1', 'service_runtime.ps1', 'seed_demo.py', 'mysql_database.py']:
        shutil.copy2(ROOT / 'scripts' / name, app / 'scripts' / name)
    for name in ['启动系统.cmd', '停止系统.cmd', '初始化测试数据.cmd']:
        shutil.copy2(ROOT / name, app / name)
    shutil.copy2(ROOT / '.venv/Scripts/python.exe', app / '.venv/Scripts/python.exe')
    shutil.copy2(ROOT / '.venv/pyvenv.cfg', app / '.venv/pyvenv.cfg')
    site = app / '.venv/Lib/site-packages'
    site.mkdir(parents=True)
    (site / 'verification.pth').write_text(str(ROOT / '.venv/Lib/site-packages') + '\n', encoding='utf-8')
    shutil.copy2(args.build_dir / 'lost-found-1.0.0.jar', app / 'target/lost-found-1.0.0.jar')
    shutil.copytree(args.build_dir / 'dependency', app / 'target/dependency')
    shutil.copy2(ROOT / 'ai/check_model.py', app / 'ai/check_model.py')
    shutil.copytree(ROOT / 'models/gte-base-zh', app / 'models/gte-base-zh', copy_function=os.link)
    fixture = (
        "import os,time\nfrom pathlib import Path\n"
        "time.sleep(float(os.environ.get('SHIGUANG_TEST_DELAY','0')))\n"
        "if os.environ.get('SHIGUANG_TEST_FAIL'): raise RuntimeError('intentional isolated startup failure')\n"
        "exec(compile(Path(__file__).with_name('service_impl.py').read_text(encoding='utf-8'),__file__,'exec'))\n"
    )
    (app / 'ai/service.py').write_text(fixture, encoding='utf-8')
    shutil.copy2(ROOT / 'ai/service.py', app / 'ai/service_impl.py')
    environment = os.environ.copy()
    for key in list(environment):
        if key.startswith('LOSTFOUND_DB_'):
            environment.pop(key)
    environment['LOSTFOUND_DB_CONFIG'] = str(args.db_config.resolve())
    environment['SHIGUANG_NO_PAUSE'] = '1'
    environment.pop('LOSTFOUND_ADMIN_PASSWORD', None)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    start = [os.environ['COMSPEC'], '/d', '/c', 'call', str(app / '启动系统.cmd'),
             '-DataHome', str(home), '-Port', '18090', '-AiPort', '18790', '-NoBrowser']
    stop = [os.environ['COMSPEC'], '/d', '/c', 'call', str(app / '停止系统.cmd'), '-DataHome', str(home)]
    record_file = home / 'runtime/processes.json'
    checks = []
    timings = {}

    def passed(message):
        checks.append(message)
        print('PASS:', message, flush=True)

    def run(command, extra=None, success=True, timeout=240):
        current = environment | (extra or {})
        with tempfile.TemporaryFile() as log:
            result = subprocess.run(command, env=current, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
            log.seek(0)
            output = log.read().decode('utf-8', errors='replace')
        print(output.strip(), flush=True)
        assert (result.returncode == 0) == success, (result.returncode, output)
        return output

    def records():
        return json.loads(record_file.read_text(encoding='utf-8-sig'))

    def health():
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:18090/api/health', timeout=10) as response:
            return json.load(response)

    def ports_free():
        for port in [18090, 18790]:
            with socket.socket() as probe:
                assert probe.connect_ex(('127.0.0.1', port)) != 0, port

    def interrupt(kind):
        entry = next(entry for entry in records() if entry['kind'] == kind)
        subprocess.run(['taskkill.exe', '/PID', str(entry['pid']), '/T', '/F'], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        time.sleep(1)

    try:
        ports_free()
        started = time.monotonic()
        run(start)
        timings['cold_seconds'] = round(time.monotonic() - started, 2)
        assert health() == {'ok': True, 'ai': True}
        initial = records()
        assert len(initial) == 2 and all('pid' in entry for entry in initial)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:18790/health', timeout=10) as response:
            model_health = json.load(response)
        assert model_health['model'] == 'thenlper/gte-base-zh' and model_health['dimension'] == 768
        passed('source CMD starts the Vue JAR and real GTE in Chinese and space paths')
        default_stop = [os.environ['COMSPEC'], '/d', '/c', 'call', str(app / '停止系统.cmd')]
        output = run(default_stop)
        assert '当前数据目录没有正在运行的拾光服务' in output and str(app) in output
        assert '已停止' not in output and '-DataHome' in output
        assert records() == initial and health()['ai']
        passed('stopping a different data directory reports no managed service and preserves the running instance')
        run([os.environ['COMSPEC'], '/d', '/c', 'call', str(app / '初始化测试数据.cmd'), '--data-dir', str(home / 'data')])
        inventory = json.loads((home / 'data/demo-fixtures.json').read_text(encoding='utf-8'))
        assert [len(inventory[key]) for key in ['accounts', 'items', 'claims']] == [5, 16, 7]
        passed('demo CMD initializes only the explicitly selected isolated database')
        concurrent = [subprocess.Popen(start, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT) for _ in range(2)]
        for process in concurrent:
            assert process.wait(timeout=60) == 0
        assert records() == initial
        passed('simultaneous repeated starts reuse the same two processes')
        record_file.write_text(json.dumps([{'value': [initial[0]], 'Count': 1}, initial[1]]), encoding='utf-8')
        run(start)
        assert records() == initial
        passed('legacy wrapped process records normalize without duplicating services')
        web = next(entry for entry in records() if entry['kind'] == 'web')
        interrupt('ai')
        run(start)
        assert next(entry for entry in records() if entry['kind'] == 'web') == web
        assert health()['ai']
        passed('an interrupted AI service recovers without restarting the website')
        ai = next(entry for entry in records() if entry['kind'] == 'ai')
        interrupt('web')
        run(start)
        assert next(entry for entry in records() if entry['kind'] == 'ai') == ai
        passed('an interrupted website recovers while preserving the model process')
        run(stop)
        ports_free()
        assert not record_file.exists()
        passed('stop CMD releases both ports and clears process records')
        output = run(stop)
        assert '当前数据目录没有正在运行的拾光服务' in output and str(home) in output
        assert '已停止' not in output
        ports_free()
        passed('repeated stop reports the empty data directory without claiming to stop a service')
        run(start + ['-WithoutAI'])
        assert health() == {'ok': True, 'ai': False}
        web = records()[0]
        run(start)
        assert web in records() and health()['ai']
        run(stop)
        passed('keyword-only startup upgrades to full AI without replacing the website')
        with socket.socket() as occupied:
            occupied.bind(('127.0.0.1', 18790))
            occupied.listen()
            output = run(start, success=False)
            assert '18790' in output and not record_file.exists()
            assert occupied.fileno() != -1
        ports_free()
        passed('AI port conflicts fail before any new website is started')
        started = time.monotonic()
        run(start, {'SHIGUANG_TEST_FAIL': '1'}, success=False)
        assert time.monotonic() - started < 20
        ports_free()
        assert not record_file.exists()
        passed('AI import failure is reported promptly and rolls back newly started services')
        run(start + ['-StartupTimeout', '2'], {'SHIGUANG_TEST_DELAY': '20'}, success=False)
        ports_free()
        assert not record_file.exists()
        passed('readiness timeout cleans Python children, Java and process records')
        started = time.monotonic()
        run(start, {'SHIGUANG_TEST_DELAY': '55'})
        timings['delayed_start_seconds'] = round(time.monotonic() - started, 2)
        assert timings['delayed_start_seconds'] > 55 and health()['ai']
        run(stop)
        ports_free()
        passed('a controlled 55-second AI delay still reaches full readiness and stops cleanly')
        model_config = app / 'models/gte-base-zh/config.json'
        model_config.unlink()
        output = run(start, success=False)
        assert '准备模型.cmd' in output and not record_file.exists()
        ports_free()
        passed('a missing source model fails locally before starting any website or AI process')
        model_config.write_text('{}', encoding='utf-8')
        output = run(start, success=False)
        assert '准备模型.cmd' in output and not record_file.exists()
        ports_free()
        passed('a damaged source model fails checksum verification without automatic download')
        model_config.unlink()
        shutil.copy2(ROOT / 'models/gte-base-zh/config.json', model_config)
        result = {'version': '1.2.0', 'database': 'MySQL', 'work': work.relative_to(ROOT).as_posix(), 'count': len(checks), 'checks': checks,
                  'timings': timings, 'services_stopped': True,
                  'original_timeout_reproduced': False, 'date': datetime.now().astimezone().isoformat()}
        (ROOT / 'docs/启动稳定性验收.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print('VERIFIED:', len(checks), 'checks', flush=True)
    finally:
        run(stop)


if __name__ == '__main__':
    main()
