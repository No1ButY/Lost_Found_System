"""Exercise source startup, recovery and failures in an isolated target directory."""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PS = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


def main():
    work = ROOT / 'target' / ('startup-v120-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    app = work / '中文 项目'
    home = work / '测试 数据'
    for folder in ['scripts', 'ai', '.venv/Scripts', 'target']:
        (app / folder).mkdir(parents=True, exist_ok=True)
    for name in ['start.ps1', 'stop.ps1', 'service_runtime.ps1', 'seed_demo.py']:
        shutil.copy2(ROOT / 'scripts' / name, app / 'scripts' / name)
    for name in ['启动系统.cmd', '停止系统.cmd', '初始化测试数据.cmd']:
        shutil.copy2(ROOT / name, app / name)
    shutil.copy2(ROOT / '.venv/Scripts/python.exe', app / '.venv/Scripts/python.exe')
    shutil.copy2(ROOT / '.venv/pyvenv.cfg', app / '.venv/pyvenv.cfg')
    shutil.copy2(ROOT / 'target/lost-found-1.0.0.jar', app / 'target/lost-found-1.0.0.jar')
    shutil.copytree(ROOT / 'target/dependency', app / 'target/dependency')
    fixture = (
        "import os,time\nfrom pathlib import Path\n"
        "time.sleep(float(os.environ.get('SHIGUANG_TEST_DELAY','0')))\n"
        "if os.environ.get('SHIGUANG_TEST_FAIL'): raise RuntimeError('intentional isolated startup failure')\n"
        f"__file__ = {str(ROOT / 'ai/service.py')!r}\n"
        "exec(compile(Path(__file__).read_text(encoding='utf-8'),__file__,'exec'))\n"
    )
    (app / 'ai/service.py').write_text(fixture, encoding='utf-8')
    environment = os.environ.copy()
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
        passed('source CMD starts the Vue JAR and real BGE in Chinese and space paths')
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
        result = {'version': '1.2.0', 'work': str(work), 'count': len(checks), 'checks': checks,
                  'timings': timings, 'services_stopped': True,
                  'original_timeout_reproduced': False, 'date': datetime.now().astimezone().isoformat()}
        (ROOT / 'docs/启动稳定性验收.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print('VERIFIED:', len(checks), 'checks', flush=True)
    finally:
        run(stop)


if __name__ == '__main__':
    main()
