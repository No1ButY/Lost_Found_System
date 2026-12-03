param([ValidateSet('true', 'false')][string]$SkipTests = 'false')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npmCommand) { throw 'Node.js 24.x, 22.x (>=22.12), or >=26 and npm are required to build the Vue frontend.' }
Push-Location -LiteralPath "$projectRoot\frontend"
try {
    $lockHash = (Get-FileHash -LiteralPath 'package-lock.json' -Algorithm SHA256).Hash
    $stamp = 'node_modules/.shiguang-lock'
    if (-not (Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $lockHash) {
        & $npmCommand.Source ci --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
        Set-Content -LiteralPath $stamp -Value $lockHash -Encoding ascii
    }
    if ($SkipTests -ne 'true') {
        & $npmCommand.Source test
        if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed.' }
    }
    & $npmCommand.Source run build
    if ($LASTEXITCODE -ne 0) { throw 'Vue production build failed.' }
    $staticOutput = [IO.Path]::GetFullPath("$projectRoot\target\classes\static")
    $expected = Join-Path ([IO.Path]::GetFullPath($projectRoot)) 'target\classes\static'
    if ($staticOutput -ne $expected) { throw 'Unexpected static output path.' }
    if (Test-Path -LiteralPath $staticOutput) { Remove-Item -LiteralPath $staticOutput -Recurse -Force }
} finally { Pop-Location }
