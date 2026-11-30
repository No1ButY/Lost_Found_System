param([string]$DataHome = '')
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $DataHome) { $DataHome = $projectRoot }
& (Join-Path $PSScriptRoot 'service_runtime.ps1') -Action Stop -AppDirectory $projectRoot -DataHome $DataHome -NoBrowser
exit $LASTEXITCODE
