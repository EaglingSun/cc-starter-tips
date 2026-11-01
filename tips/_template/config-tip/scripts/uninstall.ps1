<#
.SYNOPSIS
  my-config-tip 되돌리기 — install.ps1 이 만든 것만 지운다. 이 팁이 만든 파일이 아니면 남기고 exit 2.
#>
param(
    [string]$ConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' })
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding

$Tip = 'my-config-tip'
$Marker = "cc-starter-tips:$Tip"
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$InstallDir = Join-Path $ConfigDir "cc-starter-tips\$Tip"
$Target = Join-Path $InstallDir 'hello.txt'

if (-not (Test-Path -LiteralPath $InstallDir)) {
    Write-Host "설치된 것이 없습니다: $InstallDir"
    exit 0
}
if ((Test-Path -LiteralPath $Target) -and -not ((Get-Content -LiteralPath $Target -Raw -Encoding UTF8) -match [regex]::Escape($Marker))) {
    Write-Host "X 남겨 둠(이 팁이 만든 파일이 아님): $Target" -ForegroundColor Red
    exit 2
}

Remove-Item -LiteralPath $InstallDir -Recurse -Force
Write-Host "제거: $InstallDir"
exit 0
