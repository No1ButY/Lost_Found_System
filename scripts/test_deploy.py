from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import pymysql

import configure_mysql
import deploy_database


ROOT = Path(__file__).resolve().parents[1]


class DeploymentDatabaseTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'target').mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='deployment-test-', dir=ROOT / 'target')
        self.directory = Path(self.temporary.name)
        self.environment = patch.dict(os.environ, {}, clear=True)
        self.environment.start()
        self.application = {'host': '127.0.0.1', 'port': 3306, 'database': 'lost_found',
                            'username': 'application', 'password': 'keep-existing-secret', 'ssl_mode': 'DISABLED'}
        self.test = dict(self.application, database='lostfound_test_deploy')

    def tearDown(self):
        self.environment.stop()
        self.temporary.cleanup()

    def write_configuration(self, name, values):
        path = self.directory / name
        path.write_text(json.dumps(values), encoding='utf-8')
        return path

    def test_existing_configuration_is_preserved_without_admin_prompt(self):
        application_path = self.write_configuration('database.json', self.application)
        test_path = self.write_configuration('database-test.json', self.test)
        before = (application_path.read_bytes(), test_path.read_bytes())
        with patch.object(deploy_database, 'check_configuration', side_effect=[self.application, self.test]), \
                patch.object(deploy_database, 'prompt_admin') as prompt, patch.object(deploy_database, 'provision') as provision:
            self.assertEqual({'application_checked': True, 'test_checked': True}, deploy_database.prepare(self.directory))
        prompt.assert_not_called()
        provision.assert_not_called()
        self.assertEqual(before, (application_path.read_bytes(), test_path.read_bytes()))

    def test_missing_test_configuration_only_provisions_a_test_database(self):
        application_path = self.write_configuration('database.json', self.application)
        before = application_path.read_bytes()
        with patch.object(deploy_database, 'check_configuration', side_effect=[self.application, self.test]), \
                patch.object(deploy_database, 'prompt_admin', return_value={'username': 'administrator'}) as prompt, \
                patch.object(deploy_database, 'provision') as provision:
            deploy_database.prepare(self.directory)
        prompt.assert_called_once_with(self.application)
        provision.assert_called_once_with({'username': 'administrator'}, self.directory)
        self.assertEqual(before, application_path.read_bytes())

    def test_new_configuration_uses_provisioning_and_checks_both_connections(self):
        def provision_files(admin, directory, database):
            self.write_configuration('database.json', self.application)
            self.write_configuration('database-test.json', self.test)
        with patch.object(deploy_database, 'prompt_admin', return_value={}), \
                patch.object(deploy_database, 'provision', side_effect=provision_files) as provision, \
                patch.object(deploy_database, 'check_configuration', side_effect=[self.application, self.test]) as check:
            deploy_database.prepare(self.directory)
        provision.assert_called_once_with({}, self.directory, 'lost_found')
        self.assertEqual(2, check.call_count)

    def test_partial_configuration_is_not_replaced(self):
        path = self.write_configuration('database-test.json', self.test)
        before = path.read_bytes()
        with patch.object(deploy_database, 'prompt_admin') as prompt:
            with self.assertRaisesRegex(RuntimeError, '不完整'):
                deploy_database.prepare(self.directory)
        prompt.assert_not_called()
        self.assertEqual(before, path.read_bytes())

    def test_skip_tests_does_not_require_or_create_test_configuration(self):
        self.write_configuration('database.json', self.application)
        with patch.object(deploy_database, 'check_configuration', return_value=self.application), \
                patch.object(deploy_database, 'prompt_admin') as prompt:
            self.assertFalse(deploy_database.prepare(self.directory, skip_tests=True)['test_checked'])
        prompt.assert_not_called()

    def test_invalid_test_name_is_rejected_before_connecting(self):
        path = self.write_configuration('database-test.json', self.application)
        with patch.object(deploy_database, 'connect') as connect:
            with self.assertRaisesRegex(RuntimeError, 'lostfound_test_'):
                deploy_database.check_configuration(path, test=True)
        connect.assert_not_called()

    def test_business_and_test_database_must_have_different_names(self):
        self.write_configuration('database.json', self.application)
        self.write_configuration('database-test.json', self.test)
        with patch.object(deploy_database, 'check_configuration', return_value=self.application):
            with self.assertRaisesRegex(RuntimeError, '不同名称'):
                deploy_database.prepare(self.directory)

    def test_environment_overrides_cannot_redirect_deployment(self):
        with patch.dict(os.environ, {'LOSTFOUND_DB_DATABASE': 'production'}), \
                patch.object(deploy_database, 'prompt_admin') as prompt:
            with self.assertRaisesRegex(RuntimeError, '环境变量'):
                deploy_database.prepare(self.directory)
        prompt.assert_not_called()
        self.assertEqual([], list(self.directory.iterdir()))

    def test_unsupported_server_is_rejected(self):
        path = self.write_configuration('database.json', self.application)
        for version in ('5.7.44', '8.0.15', '11.0.0-MariaDB'):
            with self.subTest(version=version), patch.object(deploy_database, 'connect') as connect:
                connect.return_value.execute.return_value.fetchone.return_value = {'version': version}
                with self.assertRaisesRegex(RuntimeError, 'MySQL 8'):
                    deploy_database.check_configuration(path)
                connect.return_value.close.assert_called_once()

    def test_mysql_failure_does_not_print_connection_secrets(self):
        with patch.object(deploy_database, 'prepare', side_effect=pymysql.OperationalError(1045, 'private-secret')), \
                patch('sys.argv', ['deploy_database.py']), patch('sys.stderr', new_callable=io.StringIO) as output:
            self.assertEqual(1, deploy_database.main())
        self.assertIn('1045', output.getvalue())
        self.assertNotIn('private-secret', output.getvalue())

    def test_remote_provisioning_is_rejected_before_password_prompt(self):
        with patch.object(deploy_database, 'getpass') as password:
            with self.assertRaisesRegex(RuntimeError, '远程'):
                deploy_database.prompt_admin(dict(self.application, host='example.invalid'))
        password.assert_not_called()

    def test_redirected_input_does_not_fall_back_to_visible_password_entry(self):
        with patch('sys.stdin.isatty', return_value=False), patch.object(deploy_database, 'getpass') as password:
            with self.assertRaisesRegex(RuntimeError, '交互窗口'):
                deploy_database.prompt_admin()
        password.assert_not_called()

    def test_existing_configurations_are_not_overwritten_by_provisioning(self):
        path = self.write_configuration('database.json', self.application)
        before = path.read_bytes()
        with patch.object(configure_mysql.pymysql, 'connect') as connect:
            with self.assertRaisesRegex(RuntimeError, 'not overwritten'):
                configure_mysql.provision({}, self.directory, 'lost_found')
        connect.assert_not_called()
        self.assertEqual(before, path.read_bytes())

    def test_test_only_provisioning_does_not_grant_or_create_business_database(self):
        path = self.write_configuration('database.json', self.application)
        before = path.read_bytes()
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ('8.0.43',)
        admin = {'host': '127.0.0.1', 'port': 3306, 'username': 'root', 'password': 'admin-secret'}
        with patch.object(configure_mysql.pymysql, 'connect', return_value=connection):
            result = configure_mysql.provision(admin, self.directory)
        sql = '\n'.join(call.args[0] for call in cursor.execute.call_args_list)
        self.assertNotIn('`lost_found`', sql)
        self.assertNotIn('information_schema.TABLES', sql)
        self.assertIn('SELECT,INSERT,UPDATE,DELETE,CREATE,ALTER,INDEX,REFERENCES,DROP', sql)
        self.assertEqual(before, path.read_bytes())
        created = json.loads((self.directory / 'database-test.json').read_text(encoding='utf-8'))
        self.assertTrue(created['database'].startswith('lostfound_test_'))
        self.assertNotEqual('admin-secret', created['password'])
        self.assertNotIn('password', result)

    def test_nonempty_business_database_is_preserved(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ('8.0.43',)
        cursor.fetchall.return_value = [('users',)]
        admin = {'host': '127.0.0.1', 'port': 3306, 'username': 'root', 'password': 'admin-secret'}
        with patch.object(configure_mysql.pymysql, 'connect', return_value=connection):
            with self.assertRaisesRegex(RuntimeError, 'contains tables'):
                configure_mysql.provision(admin, self.directory, 'lost_found')
        sql = '\n'.join(call.args[0] for call in cursor.execute.call_args_list)
        self.assertNotIn('CREATE ', sql)
        self.assertNotIn('DROP ', sql)
        self.assertEqual([], list(self.directory.iterdir()))

    def test_failed_provisioning_only_cleans_generated_test_resources(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ('8.0.43',)
        cursor.fetchall.return_value = []
        def execute(statement, parameters=None):
            if statement.startswith('GRANT '):
                raise pymysql.OperationalError(1044, 'simulated permission failure')
        cursor.execute.side_effect = execute
        admin = {'host': '127.0.0.1', 'port': 3306, 'username': 'root', 'password': 'admin-secret'}
        with patch.object(configure_mysql.pymysql, 'connect', return_value=connection):
            with self.assertRaises(pymysql.OperationalError):
                configure_mysql.provision(admin, self.directory, 'lost_found')
        sql = '\n'.join(call.args[0] for call in cursor.execute.call_args_list)
        self.assertIn('DROP DATABASE IF EXISTS `lostfound_test_', sql)
        self.assertNotIn('DROP DATABASE IF EXISTS `lost_found`', sql)
        self.assertIn('DROP USER IF EXISTS', sql)
        self.assertEqual([], list(self.directory.iterdir()))


@unittest.skipUnless(os.name == 'nt', 'Windows deployment orchestration')
class DeploymentOrchestrationTests(unittest.TestCase):
    def run_scenario(self, switches='', failure=''):
        with tempfile.TemporaryDirectory(prefix='部署 验证-', dir=ROOT / 'target') as temporary:
            directory = Path(temporary)
            scripts = directory / 'scripts'
            scripts.mkdir()
            shutil.copy2(ROOT / 'scripts/deploy.ps1', scripts / 'deploy.ps1')
            (scripts / 'build.ps1').write_text("param([switch]$SkipTests)\n$global:deploymentStages.Add('build:' + $SkipTests.IsPresent)\n$global:LASTEXITCODE = 0\n", encoding='utf-8-sig')
            python = directory / '.venv/Scripts/python.exe'
            python.parent.mkdir(parents=True)
            python.touch()
            harness = directory / 'harness.ps1'
            harness.write_text("""$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts/deploy.ps1') SWITCHES
$global:deploymentStages = New-Object 'Collections.Generic.List[string]'
function Find-DeploymentTools { return @{ JavaHome = 'fixture-jdk'; Python = 'fixture-python'; EnvironmentPython = (Join-Path $PSScriptRoot '.venv/Scripts/python.exe') } }
function Invoke-DeploymentCommand([string]$Command, [string[]]$Arguments, [string]$Stage) {
    $global:deploymentStages.Add($Stage)
    if ($Stage -eq '配置 MySQL' -and $SkipTests -and $Arguments -notcontains '--skip-tests') { throw 'Missing database skip-tests argument' }
    if ($Stage -eq '准备模型' -and ($Arguments -notcontains '--endpoint' -or $Arguments -notcontains $ModelEndpoint)) { throw 'Missing model endpoint argument' }
    if ($Stage -eq '校验本地模型' -and $Arguments -notcontains (Join-Path $projectRoot 'ai/check_model.py')) { throw 'Missing local model verification' }
    if ($Stage -eq '校验 AI 依赖与模型离线加载' -and $Arguments[-1] -notlike '*from ai.service import health*') { throw 'Model loading must use the production AI service' }
    if ($Stage -eq 'FAILURE') { throw 'simulated failure' }
}
$failed = $false
try { Invoke-SourceDeployment } catch { $failed = $true }
Write-Output ('RESULT:' + (ConvertTo-Json -Compress @{ failed = $failed; stages = @($global:deploymentStages); runtime_created = (Test-Path (Join-Path $PSScriptRoot 'runtime')) }))
""".replace('SWITCHES', switches).replace('FAILURE', failure), encoding='utf-8-sig')
            environment = {key: value for key, value in os.environ.items()
                           if not key.startswith('LOSTFOUND_DB_') and key != 'LOSTFOUND_TEST_DB_CONFIG'}
            environment['PYTHONUTF8'] = '1'
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(harness)],
                                    env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            output = result.stdout.decode('utf-8', errors='replace')
            self.assertEqual(0, result.returncode, output)
            record = next(line[7:] for line in output.splitlines() if line.startswith('RESULT:'))
            return json.loads(record)

    def test_check_only_does_not_create_runtime_or_invoke_mutating_stages(self):
        result = self.run_scenario('-CheckOnly -Start')
        self.assertFalse(result['failed'])
        self.assertEqual([], result['stages'])
        self.assertFalse(result['runtime_created'])

    def test_database_failure_stops_before_model_build_and_start(self):
        result = self.run_scenario('-Start', '配置 MySQL')
        self.assertTrue(result['failed'])
        self.assertEqual(['安装 Python 依赖', '配置 MySQL'], result['stages'])

    def test_model_failure_stops_before_build_and_start(self):
        result = self.run_scenario('-Start', '准备模型')
        self.assertTrue(result['failed'])
        self.assertNotIn('build:False', result['stages'])
        self.assertNotIn('启动系统', result['stages'])

    def test_model_checksum_failure_stops_before_build_and_start(self):
        result = self.run_scenario('-Start', '校验本地模型')
        self.assertTrue(result['failed'])
        self.assertEqual(['安装 Python 依赖', '配置 MySQL', '准备模型', '校验本地模型'], result['stages'])

    def test_custom_https_model_endpoint_is_forwarded_to_downloader(self):
        result = self.run_scenario("-ModelEndpoint 'https://models.example.invalid'")
        self.assertFalse(result['failed'])
        self.assertIn('准备模型', result['stages'])

    def test_http_model_endpoint_is_rejected_before_mutating_stages(self):
        result = self.run_scenario("-ModelEndpoint 'http://models.example.invalid'")
        self.assertTrue(result['failed'])
        self.assertEqual([], result['stages'])
        self.assertFalse(result['runtime_created'])

    def test_default_build_runs_tests_and_does_not_start_services(self):
        result = self.run_scenario()
        self.assertFalse(result['failed'])
        self.assertEqual(['安装 Python 依赖', '配置 MySQL', '准备模型', '校验本地模型',
                          '校验 AI 依赖与模型离线加载', 'build:False'], result['stages'])
        self.assertNotIn('启动系统', result['stages'])

    def test_start_and_skip_tests_are_explicitly_forwarded(self):
        result = self.run_scenario('-Start -SkipTests')
        self.assertFalse(result['failed'])
        self.assertIn('build:True', result['stages'])
        self.assertEqual('启动系统', result['stages'][-1])

    def test_invalid_java_home_fails_without_creating_files(self):
        with tempfile.TemporaryDirectory(prefix='deployment-preflight-', dir=ROOT / 'target') as temporary:
            directory = Path(temporary)
            (directory / 'scripts').mkdir()
            shutil.copy2(ROOT / 'scripts/deploy.ps1', directory / 'scripts/deploy.ps1')
            environment = os.environ.copy()
            environment['JAVA_HOME'] = str(directory / 'missing-jdk')
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                                     str(directory / 'scripts/deploy.ps1'), '-CheckOnly'], env=environment,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(1, result.returncode)
            self.assertIn(b'JAVA_HOME', result.stdout)
            self.assertFalse((directory / 'runtime').exists())
            self.assertFalse((directory / 'data').exists())
            self.assertFalse((directory / '.venv').exists())


@unittest.skipUnless(os.name == 'nt', 'Windows tool resolution')
class ToolResolutionTests(unittest.TestCase):
    def run_harness(self, source, body):
        (ROOT / 'target').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='tool-resolution-', dir=ROOT / 'target') as temporary:
            harness = Path(temporary) / 'harness.ps1'
            source_path = str(ROOT / source).replace("'", "''")
            harness.write_text("""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$tokens = $null
$errors = $null
$tree = [Management.Automation.Language.Parser]::ParseFile('SOURCE', [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'PowerShell parse failed' }
$tree.FindAll({ param($entry) $entry -is [Management.Automation.Language.FunctionDefinitionAst] }, $false) | ForEach-Object {
    Invoke-Expression $_.Extent.Text
}
""".replace('SOURCE', source_path) + body, encoding='utf-8-sig')
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(harness)],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(0, result.returncode, result.stdout.decode('utf-8', errors='replace'))

    def test_node_engine_boundaries(self):
        self.run_harness('scripts/deploy.ps1', """
$projectRoot = $PSScriptRoot
$env:JAVA_HOME = $PSScriptRoot
$PythonPath = 'fixture-python'
function Test-Path { return $true }
function Get-Command { param($Name, $ErrorAction) return @{ Source = $Name } }
function Read-ToolOutput($Command, $Arguments) {
    if ($Command -like '*javac.exe') { return 'javac 21.0.1' }
    if ($Command -like '*java.exe') { return 'openjdk 21.0.1' }
    if ($Command -eq 'node.exe') { return $script:nodeVersion }
    return '{"executable":"fixture-python","version":[3,13],"bits":64}'
}
$cases = @{'v22.11.0'=$false; 'v22.12.0'=$true; 'v23.0.0'=$false; 'v24.0.0'=$true; 'v25.0.0'=$false; 'v26.0.0'=$true}
foreach ($version in $cases.Keys) {
    $script:nodeVersion = $version
    $accepted = $false
    try { $null = Find-DeploymentTools; $accepted = $true } catch {
        if ($_.Exception.Message -notlike '*Node.js*') { throw }
    }
    if ($accepted -ne $cases[$version]) { throw "Wrong Node acceptance: $version" }
}
""")

    def test_java_home_works_without_path_and_overrides_other_java(self):
        self.run_harness('scripts/service_runtime.ps1', """
$compiler = (Get-Command javac.exe).Source
if (-not $env:JAVA_HOME) { $env:JAVA_HOME = Split-Path -Parent (Split-Path -Parent $compiler) }
$expected = Join-Path $env:JAVA_HOME 'bin/java.exe'
$env:PATH = "$env:SystemRoot\\System32"
function Get-Command { throw 'PATH Java must not be used when JAVA_HOME is set' }
if ((Resolve-SourceJava) -ne $expected) { throw 'Wrong Java selected' }
""")

    def test_invalid_java_home_does_not_fall_back_to_path(self):
        self.run_harness('scripts/service_runtime.ps1', """
$env:JAVA_HOME = Join-Path $PSScriptRoot 'missing-jdk'
try { $null = Resolve-SourceJava; throw 'Unexpected acceptance' } catch {
    if ($_.Exception.Message -notlike '*JAVA_HOME*') { throw }
}
""")

    def test_path_fallback_accepts_java_21_and_rejects_java_17(self):
        self.run_harness('scripts/service_runtime.ps1', """
$env:JAVA_HOME = ''
$fixture = Join-Path $PSScriptRoot 'java.cmd'
function Get-Command { param($Name, $ErrorAction) return @{ Source = $fixture } }
foreach ($major in @(21,17)) {
    [IO.File]::WriteAllText($fixture, "@echo off`r`necho openjdk $major.0.1`r`nexit /b 0`r`n")
    $accepted = $false
    try { $null = Resolve-SourceJava; $accepted = $true } catch {
        if ($_.Exception.Message -notlike '*Java 21*') { throw }
    }
    if ($accepted -ne ($major -eq 21)) { throw "Wrong Java acceptance: $major" }
}
""")

    def test_missing_java_has_actionable_error(self):
        self.run_harness('scripts/service_runtime.ps1', """
$env:JAVA_HOME = ''
function Get-Command { param($Name, $ErrorAction) return $null }
try { $null = Resolve-SourceJava; throw 'Unexpected acceptance' } catch {
    if ($_.Exception.Message -notlike '*JAVA_HOME*PATH*') { throw }
}
""")


if __name__ == '__main__':
    with redirect_stdout(io.StringIO()):
        unittest.main()
