param(
    [ValidateSet('Start','Stop')][string]$Action = 'Start',
    [ValidateSet('Source','Bundled')][string]$Layout = 'Source',
    [Parameter(Mandatory=$true)][string]$AppDirectory,
    [Parameter(Mandatory=$true)][string]$DataHome,
    [string]$DatabaseConfig = '',
    [string]$ErrorFile = '',
    [ValidateRange(1,65535)][int]$Port = 8080,
    [ValidateRange(1,65535)][int]$AiPort = 8765,
    [ValidateRange(1,600)][int]$StartupTimeout = 180,
    [switch]$WithoutAI,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$AppDirectory = [IO.Path]::GetFullPath($AppDirectory).TrimEnd('\')
$DataHome = [IO.Path]::GetFullPath($DataHome).TrimEnd('\')
$runDirectory = Join-Path $DataHome 'runtime'
$dataDirectory = Join-Path $DataHome 'data'
$recordPath = Join-Path $runDirectory 'processes.json'
$operationLock = $null
$lockOwned = $false

function Resolve-SourceJava {
    if ($env:JAVA_HOME) {
        $sourceJava = Join-Path $env:JAVA_HOME 'bin/java.exe'
        if (-not (Test-Path -LiteralPath $sourceJava -PathType Leaf)) { throw 'JAVA_HOME 无效，请将它指向 JDK 21 或更高版本的安装目录。' }
    } else {
        $javaCommand = Get-Command java.exe -ErrorAction SilentlyContinue
        if (-not $javaCommand) { throw '未找到 Java 21，请配置 JAVA_HOME 或 PATH 后重新启动。' }
        $sourceJava = $javaCommand.Source
    }
    $javaVersion = & $sourceJava --version 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $javaVersion -notmatch '(?m)^(?:openjdk|java) (\d+)' -or [int]$Matches[1] -lt 21) {
        throw '启动需要 Java 21 或更高版本，请检查 JAVA_HOME 或 PATH。'
    }
    return $sourceJava
}

function Expand-Record($entry) {
    if ($null -ne $entry.pid) { return $entry }
    if ($null -ne $entry.value) {
        foreach ($nested in $entry.value) { Expand-Record $nested }
        return
    }
    throw '后台进程记录损坏，请保留 runtime 目录以便排查。'
}
function Read-Records {
    if (Test-Path -LiteralPath $recordPath) {
        foreach ($entry in (Get-Content -LiteralPath $recordPath -Raw -Encoding UTF8 | ConvertFrom-Json)) { Expand-Record $entry }
    }
}
function Save-Records($entries) {
    if (@($entries).Count -eq 0) {
        if (Test-Path -LiteralPath $recordPath) { Remove-Item -LiteralPath $recordPath }
    } else {
        $json = ConvertTo-Json -InputObject @($entries) -Depth 5
        [IO.File]::WriteAllText($recordPath, $json, (New-Object Text.UTF8Encoding($false)))
    }
}
function Find-Service($entry) {
    if ($entry.kind -notin @('web','ai')) { throw '后台进程记录类型不正确。' }
    $candidate = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
    if (-not $candidate) { return $null }
    if ($candidate.StartTime.ToUniversalTime().ToString('o') -ne $entry.started) { return $null }
    $details = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.pid)"
    if (-not $details) { return $null }
    $candidate.Refresh()
    if ($candidate.HasExited) { return $null }
    $expected = if ($entry.kind -eq 'web') { 'cn.campus.lostfound.Server' } else { 'ai.service:app' }
    if (-not $details.CommandLine -or -not $details.CommandLine.Contains($expected) -or -not $details.CommandLine.Contains($AppDirectory)) {
        throw '后台记录与本项目进程不一致，已停止操作。'
    }
    return $candidate
}
function Stop-Service($entry) {
    $candidate = Find-Service $entry
    if (-not $candidate) { return }
    if ($entry.kind -eq 'ai') {
        $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($candidate.Id)" | Where-Object {
            $_.CommandLine -and $_.CommandLine.Contains('ai.service:app') -and $_.CommandLine.Contains($AppDirectory)
        })
        foreach ($child in $children) {
            $childProcess = Get-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
            if ($childProcess -and $childProcess.StartTime.ToUniversalTime() -ge $candidate.StartTime.ToUniversalTime()) {
                Stop-Process -Id $childProcess.Id -ErrorAction SilentlyContinue
                if (-not $childProcess.WaitForExit(15000)) { throw 'AI 子进程未能及时停止。' }
            }
        }
    }
    $candidate.Refresh()
    if (-not $candidate.HasExited) { Stop-Process -Id $candidate.Id -ErrorAction Stop }
    if (-not $candidate.WaitForExit(15000)) { throw '后台服务未能及时停止。' }
}
function Assert-PortAvailable([int]$ListenPort) {
    $probe = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, $ListenPort)
    try { $probe.Start() }
    catch { throw "端口 $ListenPort 正在被其他程序使用。请先停止占用该端口的程序。" }
    finally { $probe.Stop() }
}
function Request-Health([int]$ListenPort, [string]$Path) {
    try { return Invoke-RestMethod -Uri "http://127.0.0.1:$ListenPort$Path" -TimeoutSec 2 }
    catch { return $null }
}
try {
    New-Item -ItemType Directory -Force -Path $runDirectory | Out-Null
    $hashProvider = [Security.Cryptography.SHA256]::Create()
    try { $hash = [BitConverter]::ToString($hashProvider.ComputeHash([Text.Encoding]::UTF8.GetBytes($DataHome.ToLowerInvariant()))).Replace('-','') }
    finally { $hashProvider.Dispose() }
    $operationLock = New-Object Threading.Mutex($false, "Local\ShiguangLostFound-$hash")
    try { $lockOwned = $operationLock.WaitOne(210000) }
    catch [Threading.AbandonedMutexException] { $lockOwned = $true }
    if (-not $lockOwned) { throw '另一个启动或停止操作尚未完成，请稍后重试。' }
    $records = @(Read-Records)
    $running = @($records | Where-Object { Find-Service $_ })
    if ($Action -eq 'Stop') {
        foreach ($entry in $running) { Stop-Service $entry }
        Save-Records @()
        if ($running.Count -eq 0) {
            Write-Output "当前数据目录没有正在运行的拾光服务：$DataHome"
            Write-Output '如端口仍被占用，请确认启动与停止使用相同的数据目录（-DataHome），或检查其他实例。'
        } else {
            Write-Output "拾光系统已停止。数据目录：$DataHome"
        }
        exit 0
    }
    if (-not $WithoutAI -and $Port -eq $AiPort) { throw '网站和 AI 服务必须使用不同端口。' }
    if (-not $DatabaseConfig) { $DatabaseConfig = $env:LOSTFOUND_DB_CONFIG }
    if (-not $DatabaseConfig) { $DatabaseConfig = Join-Path $dataDirectory 'database.json' }
    $DatabaseConfig = [IO.Path]::GetFullPath($DatabaseConfig)
    if (-not (Test-Path -LiteralPath $DatabaseConfig) -and -not $env:LOSTFOUND_DB_USERNAME) { throw "MySQL 配置缺失：$DatabaseConfig。请按 docs/MySQL部署与迁移.md 配置数据库；不会回退到 SQLite。" }
    foreach ($entry in $running) {
        $expectedPort = if ($entry.kind -eq 'web') { $Port } else { $AiPort }
        if ($entry.port -and $entry.port -ne $expectedPort) { throw '该数据目录已有其他端口的服务，请先停止再切换端口。' }
    }
    if (@($running | Where-Object kind -eq 'web').Count -gt 1 -or @($running | Where-Object kind -eq 'ai').Count -gt 1) { throw '后台存在重复服务，请先停止系统。' }
    $needsWeb = -not ($running.kind -contains 'web')
    $needsAI = -not $WithoutAI -and -not ($running.kind -contains 'ai')
    if ($needsWeb) { Assert-PortAvailable $Port }
    if ($needsAI) { Assert-PortAvailable $AiPort }
    if ($Layout -eq 'Bundled') {
        $javaPath = Join-Path $AppDirectory 'java\bin\java.exe'
        $pythonPath = Join-Path $AppDirectory 'python\python.exe'
        $jarPath = Join-Path $AppDirectory 'app.jar'
        $libraryPath = Join-Path $AppDirectory 'lib'
    } else {
        $javaPath = Resolve-SourceJava
        $pythonPath = Join-Path $AppDirectory '.venv\Scripts\python.exe'
        $jarPath = Join-Path $AppDirectory 'target\lost-found-1.0.0.jar'
        $libraryPath = Join-Path $AppDirectory 'target\dependency'
    }
    if ($needsWeb -and (-not (Test-Path -LiteralPath $javaPath) -or -not (Test-Path -LiteralPath $jarPath) -or -not (Test-Path -LiteralPath $libraryPath))) { throw '网站运行文件缺失。源码版请先运行 scripts/build.ps1；安装版请重新安装。' }
    if ($needsAI -and -not (Test-Path -LiteralPath $pythonPath)) { throw "AI 运行环境缺失：$pythonPath。源码版请按 README 准备 .venv；安装版请重新安装。" }
    if ($needsAI -and $Layout -eq 'Source') {
        $modelCheck = Join-Path $AppDirectory 'ai/check_model.py'
        if (-not (Test-Path -LiteralPath $modelCheck -PathType Leaf)) { throw '模型自检程序缺失，请恢复源码中的 ai/check_model.py。' }
        & $pythonPath -X utf8 -B $modelCheck
        if ($LASTEXITCODE -ne 0) { throw '本地模型校验失败。请先停止本项目服务并双击“准备模型.cmd”，完成后重新启动。' }
    }
    if ($needsAI -and $Layout -eq 'Bundled') {
        $runtimeCheck = Join-Path $AppDirectory 'ai\runtime_check.py'
        if (-not (Test-Path -LiteralPath $runtimeCheck)) { throw "内置 Python 自检程序缺失，请重新安装。解释器：$pythonPath" }
        $diagnosticOutput = & $pythonPath -I -B $runtimeCheck --app-root $AppDirectory
        $diagnosticExitCode = $LASTEXITCODE
        if (-not $diagnosticOutput) { throw "内置 Python 无法启动，请重新安装。解释器：$pythonPath" }
        $diagnostic = $diagnosticOutput | ConvertFrom-Json
        $diagnostic | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $runDirectory 'python-runtime.json') -Encoding UTF8
        if ($diagnosticExitCode -ne 0 -or -not $diagnostic.ok) { throw "内置 Python 自检失败：$($diagnostic.errors -join '；')。解释器：$($diagnostic.executable)，版本：$($diagnostic.version)" }
    }
    $newRecords = @()
    $timer = [Diagnostics.Stopwatch]::StartNew()
    try {
        if ($needsAI) {
            $aiArguments = @('-B','-u','-m','uvicorn','ai.service:app','--app-dir',('"' + $AppDirectory + '"'),'--host','127.0.0.1','--port',"$AiPort",'--no-access-log')
            if ($Layout -eq 'Bundled') { $aiArguments = @('-I') + $aiArguments }
            $aiProcess = Start-Process -FilePath $pythonPath -ArgumentList $aiArguments -WorkingDirectory $DataHome -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDirectory 'ai.out.log') -RedirectStandardError (Join-Path $runDirectory 'ai.err.log')
            $newRecords += @{pid=$aiProcess.Id;kind='ai';started=$aiProcess.StartTime.ToUniversalTime().ToString('o');port=$AiPort}
            Save-Records @($running + $newRecords)
        }
        if ($needsWeb) {
            $classPath = $jarPath + ';' + (Join-Path $libraryPath '*')
            $javaArguments = @('-Dfile.encoding=UTF-8',('"-Dapp.data=' + $dataDirectory + '"'),('"-Dapp.db.config=' + $DatabaseConfig + '"'),"-Dapp.port=$Port","-Dapp.ai=http://127.0.0.1:$AiPort",'-cp',('"' + $classPath + '"'),'cn.campus.lostfound.Server')
            $webProcess = Start-Process -FilePath $javaPath -ArgumentList $javaArguments -WorkingDirectory $DataHome -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDirectory 'web.out.log') -RedirectStandardError (Join-Path $runDirectory 'web.err.log')
            $newRecords += @{pid=$webProcess.Id;kind='web';started=$webProcess.StartTime.ToUniversalTime().ToString('o');port=$Port}
            Save-Records @($running + $newRecords)
        }
        $ready = $false
        $lastProgress = -10
        while ($timer.Elapsed.TotalSeconds -lt $StartupTimeout) {
            foreach ($entry in @($running + $newRecords)) {
                if (-not (Find-Service $entry)) { throw "$($entry.kind) 服务已退出。请查看 $runDirectory 中对应的 err.log。" }
            }
            $aiHealth = if ($WithoutAI) { $null } else { Request-Health $AiPort '/health' }
            $health = Request-Health $Port '/api/health'
            if ($health.ok -and ($WithoutAI -or ($aiHealth.ok -and $health.ai))) { $ready = $true; break }
            if ($timer.Elapsed.TotalSeconds - $lastProgress -ge 10) {
                Write-Output ("正在启动：网站{0}，AI {1}，已等待 {2} 秒。" -f $(if ($health.ok) {'已连接'} else {'加载中'}), $(if ($WithoutAI) {'未启用'} elseif ($aiHealth.ok) {'已连接'} else {'加载中'}), [int]$timer.Elapsed.TotalSeconds)
                $lastProgress = $timer.Elapsed.TotalSeconds
            }
            Start-Sleep -Milliseconds 500
        }
        if (-not $ready) { throw "启动等待超过 $StartupTimeout 秒。请检查 $runDirectory 中的 ai.err.log 和 web.err.log。" }
        Save-Records @($running + $newRecords)
        $status = @{layout=$Layout;seconds=[Math]::Round($timer.Elapsed.TotalSeconds,2);web=$true;ai=[bool]$health.ai;new_services=$newRecords.Count;reused_services=$running.Count;utc=[DateTime]::UtcNow.ToString('o')}
        $status | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDirectory 'last-startup.json') -Encoding UTF8
        Write-Output "拾光系统已就绪：http://127.0.0.1:$Port"
        if (-not $NoBrowser) {
            try { Start-Process -FilePath "http://127.0.0.1:$Port" | Out-Null }
            catch { Write-Warning "系统已启动，请手动访问 http://127.0.0.1:$Port" }
        }
    } catch {
        $failure = $_
        $remaining = @($running)
        foreach ($entry in $newRecords) {
            try { Stop-Service $entry } catch { $remaining += $entry }
        }
        Save-Records $remaining
        throw $failure
    }
    exit 0
} catch {
    if ($ErrorFile) {
        try { [IO.File]::WriteAllText($ErrorFile, $_.Exception.Message, (New-Object Text.UTF8Encoding($false))) } catch {}
    }
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($lockOwned) { $operationLock.ReleaseMutex() }
    if ($operationLock) { $operationLock.Dispose() }
}
