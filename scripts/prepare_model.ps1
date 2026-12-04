param(
    [string]$Endpoint = 'https://huggingface.co',
    [string]$PythonPath = ''
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$candidates = @()
if ($PythonPath) {
    $candidates += @{ Path = $PythonPath; Arguments = @() }
} else {
    $environmentPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
    if (Test-Path -LiteralPath $environmentPython -PathType Leaf) {
        $candidates += @{ Path = $environmentPython; Arguments = @() }
    }
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($launcher) { $candidates += @{ Path = $launcher.Source; Arguments = @('-3.13') } }
    $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($python) { $candidates += @{ Path = $python.Source; Arguments = @() } }
}
try {
    [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
    foreach ($candidate in $candidates) {
        try {
            $probe = @($candidate.Arguments) + @('-X', 'utf8', '-B', '-c', "import json,sys,struct; print(json.dumps(dict(executable=sys.executable,version=list(sys.version_info[:2]),bits=struct.calcsize('P')*8)))")
            $output = & $candidate.Path @probe 2>$null
            if ($LASTEXITCODE -ne 0) { continue }
            $details = $output | ConvertFrom-Json
            if ($details.version[0] -ne 3 -or $details.version[1] -ne 13 -or $details.bits -ne 64) { continue }
        } catch { continue }
        Write-Host '仅准备当前项目的模型文件；请先停止本项目的网站和 AI 服务。'
        & $details.executable -X utf8 -B (Join-Path $projectRoot 'ai/download_model.py') --endpoint $Endpoint
        exit $LASTEXITCODE
    }
    throw '需要 Python 3.13 x64。安装后重新运行，或使用 -PythonPath 指定解释器。此入口不需要先安装 AI 依赖。'
} catch {
    Write-Host ('模型准备未完成：' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
