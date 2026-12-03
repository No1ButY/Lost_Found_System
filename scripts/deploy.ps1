param(
    [switch]$Start,
    [switch]$CheckOnly,
    [switch]$SkipTests,
    [string]$PythonPath = '',
    [ValidatePattern('^[A-Za-z0-9_]{1,48}$')][string]$Database = 'lost_found',
    [string]$ModelEndpoint = 'https://huggingface.co'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot

function Read-ToolOutput([string]$Command, [string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    $output = & $Command @Arguments 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw "无法运行：$Command。请检查安装及 PATH。" }
    return $output.Trim()
}

function Find-DeploymentTools {
    $javaHome = $env:JAVA_HOME
    if ($javaHome) {
        $java = Join-Path $javaHome 'bin/java.exe'
        $javac = Join-Path $javaHome 'bin/javac.exe'
        if (-not (Test-Path -LiteralPath $java) -or -not (Test-Path -LiteralPath $javac)) {
            throw 'JAVA_HOME 无效，请将它指向 JDK 21 安装目录，然后重新打开部署入口。'
        }
    } else {
        $compiler = Get-Command javac.exe -ErrorAction SilentlyContinue
        if (-not $compiler) { throw '缺少 JDK 21：安装并配置 JAVA_HOME 或 PATH 后重新运行。' }
        $javac = $compiler.Source
        $javaHome = Split-Path -Parent (Split-Path -Parent $javac)
        $java = Join-Path $javaHome 'bin/java.exe'
    }
    $javaVersion = Read-ToolOutput $java @('--version')
    $compilerVersion = Read-ToolOutput $javac @('-version')
    if ($javaVersion -notmatch '(?m)^(?:openjdk|java) (\d+)' -or [int]$Matches[1] -lt 21) {
        throw '需要 JDK 21 或更高版本；请检查 JAVA_HOME。'
    }
    $javaMajor = [int]$Matches[1]
    if ($compilerVersion -notmatch '^javac (\d+)' -or [int]$Matches[1] -ne $javaMajor) {
        throw 'java 与 javac 必须来自同一 JDK，且版本至少为 21。'
    }
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $node -or -not $npm) { throw '缺少 Node.js 和 npm：请安装 Node.js 24.x，或 22.x（至少 22.12）/26+ 后重新运行。' }
    $nodeVersion = Read-ToolOutput $node.Source @('--version')
    if ($nodeVersion -notmatch '^v(\d+)\.(\d+)\.' -or
        -not (([int]$Matches[1] -eq 22 -and [int]$Matches[2] -ge 12) -or [int]$Matches[1] -eq 24 -or [int]$Matches[1] -ge 26)) {
        throw '需要 Node.js 24.x，或 22.x（至少 22.12）/26+；不支持 23.x、25.x。'
    }
    $environmentPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
    $candidates = @()
    if (Test-Path -LiteralPath (Join-Path $projectRoot '.venv')) {
        if (-not (Test-Path -LiteralPath $environmentPython)) { throw '.venv 不完整，请先备份该环境并移出项目，再重新部署。' }
        $candidates += @{ Path = $environmentPython; Arguments = @() }
    } elseif ($PythonPath) {
        $candidates += @{ Path = $PythonPath; Arguments = @() }
    } else {
        $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($launcher) { $candidates += @{ Path = $launcher.Source; Arguments = @('-3.13') } }
        $python = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($python) { $candidates += @{ Path = $python.Source; Arguments = @() } }
    }
    foreach ($candidate in $candidates) {
        try {
            $probe = @($candidate.Arguments) + @('-c', "import json,sys,struct; print(json.dumps(dict(executable=sys.executable,version=list(sys.version_info[:2]),bits=struct.calcsize('P')*8)))")
            $details = Read-ToolOutput $candidate.Path $probe | ConvertFrom-Json
            if ($details.version[0] -eq 3 -and $details.version[1] -eq 13 -and $details.bits -eq 64) {
                Write-Host "环境检查通过：JDK $javaMajor，Node.js $nodeVersion，Python 3.13 x64。"
                return @{ JavaHome = $javaHome; Python = $details.executable; EnvironmentPython = $environmentPython }
            }
        } catch { }
    }
    throw '需要 Python 3.13 x64。已有 .venv 必须也是此版本；可用 -PythonPath 指定解释器。'
}

function Invoke-DeploymentCommand([string]$Command, [string[]]$Arguments, [string]$Stage) {
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Stage 未完成（退出码 $LASTEXITCODE）。修正上方原因后，可重新运行部署入口。" }
}

function Invoke-SourceDeployment {
    $tools = Find-DeploymentTools
    $overrides = @(Get-ChildItem Env: | Where-Object { $_.Name -like 'LOSTFOUND_DB_*' -or $_.Name -eq 'LOSTFOUND_TEST_DB_CONFIG' })
    if ($overrides.Count -gt 0) { throw '检测到数据库环境变量覆盖。请在没有这些覆盖变量的新窗口部署，使用 data 中的连接配置。' }
    if ($CheckOnly) {
        Write-Host '检查结束，未创建或修改文件，未连接数据库。'
        Write-Host 'MySQL 需已安装并运行；正式部署时将检查连接、复用或创建配置，并下载依赖与模型。'
        return
    }
    $endpoint = $null
    if (-not [Uri]::TryCreate($ModelEndpoint, [UriKind]::Absolute, [ref]$endpoint) -or $endpoint.Scheme -ne 'https') {
        throw '模型下载地址必须使用 HTTPS。'
    }
    $runDirectory = Join-Path $projectRoot 'runtime'
    New-Item -ItemType Directory -Force -Path $runDirectory | Out-Null
    $lock = $null
    try {
        try { $lock = [IO.File]::Open((Join-Path $runDirectory 'deployment.lock'), 'OpenOrCreate', 'ReadWrite', 'None') }
        catch { throw '另一部署操作正在运行，请等待完成后再试。' }
        $env:JAVA_HOME = $tools.JavaHome
        $env:PYTHONDONTWRITEBYTECODE = '1'
        Write-Host '[1/5] 准备项目 Python 环境与依赖'
        if (-not (Test-Path -LiteralPath $tools.EnvironmentPython)) {
            Invoke-DeploymentCommand $tools.Python @('-m', 'venv', (Join-Path $projectRoot '.venv')) '创建 Python 环境'
        }
        Invoke-DeploymentCommand $tools.EnvironmentPython @('-m', 'pip', 'install', '-r', (Join-Path $projectRoot 'ai/requirements.txt'), '-r', (Join-Path $projectRoot 'scripts/requirements.txt')) '安装 Python 依赖'
        Write-Host '[2/5] 检查 MySQL 并准备连接配置'
        $databaseArguments = @('-B', (Join-Path $PSScriptRoot 'deploy_database.py'), '--data-dir', (Join-Path $projectRoot 'data'), '--database', $Database)
        if ($SkipTests) { $databaseArguments += '--skip-tests' }
        Invoke-DeploymentCommand $tools.EnvironmentPython $databaseArguments '配置 MySQL'
        Write-Host '[3/5] 下载并校验本地语义模型'
        Invoke-DeploymentCommand $tools.EnvironmentPython @('-B', (Join-Path $projectRoot 'ai/download_model.py'), '--endpoint', $ModelEndpoint) '准备模型'
        Invoke-DeploymentCommand $tools.EnvironmentPython @('-B', '-c', "import torch,transformers,fastapi,uvicorn,pymysql; from transformers import AutoTokenizer,AutoModel; AutoTokenizer.from_pretrained('models/bge-small-zh-v1.5',local_files_only=True,trust_remote_code=False); AutoModel.from_pretrained('models/bge-small-zh-v1.5',local_files_only=True,trust_remote_code=False); print('AI dependencies and local model loaded successfully.')") '校验 AI 依赖与模型离线加载'
        Write-Host '[4/5] 安装前端依赖、构建项目并运行测试'
        if ($SkipTests) { & (Join-Path $PSScriptRoot 'build.ps1') -SkipTests }
        else { & (Join-Path $PSScriptRoot 'build.ps1') }
        if ($LASTEXITCODE -ne 0) { throw '项目构建失败。' }
        if ($Start) {
            Write-Host '[5/5] 启动网站与模型服务'
            Invoke-DeploymentCommand 'powershell.exe' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'start.ps1')) '启动系统'
        } else { Write-Host '[5/5] 部署完成，可双击项目根目录的“启动系统.cmd”。' }
        Write-Host '全新数据库默认管理员：admin / 123456，首次登录后请修改密码。已有账号密码保持原值。'
        Write-Host '如需虚构演示数据，首次启动建表后再执行 sql/02-semantic-demo.sql。'
    } finally {
        if ($lock) { $lock.Dispose() }
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    $originalLocation = Get-Location
    $originalJavaHome = $env:JAVA_HOME
    $originalBytecode = $env:PYTHONDONTWRITEBYTECODE
    try {
        Set-Location -LiteralPath $projectRoot
        [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
        Invoke-SourceDeployment
        exit 0
    } catch {
        Write-Host ("部署未完成：" + $_.Exception.Message) -ForegroundColor Red
        exit 1
    } finally {
        $env:JAVA_HOME = $originalJavaHome
        $env:PYTHONDONTWRITEBYTECODE = $originalBytecode
        Set-Location -LiteralPath $originalLocation
    }
}
