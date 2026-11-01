<#
.SYNOPSIS
  statusline-3line 되돌리기 — statusLine 을 설치 전 값으로 돌리고 이 팁이 놓은 파일만 지운다.

.DESCRIPTION
  - 설치 폴더의 ccstatusline-ctx.ps1 에 이 팁 표식이 없으면 아무것도 지우지 않고 exit 2
  - settings.json 의 statusLine 이 이 팁 값일 때만 되돌린다: 백업 값으로 복원 / 설치 전에 없던 키면 삭제.
    설치 뒤 사용자가 바꾼 값이면 그대로 둔다(덮지 않음)
  - $K\cc-starter-tips\statusline-3line\(팁 전용 엔진 engine\ 포함)과 백업 파일을 지우고, 비게 된 backup\ · cc-starter-tips\ 폴더도 지운다
  - 전역 ccstatusline 은 설치한 적이 없으므로 건드리지 않는다(v0.1 로 전역 설치했다면 npm uninstall -g ccstatusline)
#>
param(
    [string]$ConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' })
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding

$Tip = 'statusline-3line'
$Marker = "cc-starter-tips:$Tip"
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$Root = Join-Path $ConfigDir 'cc-starter-tips'
$InstallDir = Join-Path $Root $Tip
$CtxDst = Join-Path $InstallDir 'ccstatusline-ctx.ps1'
$CfgDst = Join-Path $InstallDir 'ccstatusline-settings.json'
$BackupDir = Join-Path $Root 'backup'
$Backup = Join-Path $BackupDir "$Tip.json"
$Settings = Join-Path $ConfigDir 'settings.json'

function Invoke-Native([scriptblock]$Block) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Block } finally { $ErrorActionPreference = $prev }
}

function Remove-IfEmpty([string]$Dir) {
    if ((Test-Path -LiteralPath $Dir) -and -not (Get-ChildItem -LiteralPath $Dir -Force | Select-Object -First 1)) {
        Remove-Item -LiteralPath $Dir -Force
    }
}

if ((Test-Path -LiteralPath $CtxDst) -and -not ((Get-Content -LiteralPath $CtxDst -Raw -Encoding UTF8) -match [regex]::Escape($Marker))) {
    Write-Host "X 남겨 둠(이 팁이 만든 파일이 아님): $CtxDst"
    exit 2
}

$installed = (Test-Path -LiteralPath $InstallDir) -or (Test-Path -LiteralPath $Backup)

if (Test-Path -LiteralPath $Settings) {
    Invoke-Native { & node (Join-Path $PSScriptRoot 'merge-settings.mjs') uninstall $Settings $Backup $CfgDst }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAIL uninstall: settings.json 되돌리기 실패 — 설치 파일과 백업은 남겨 두었습니다"
        exit 1
    }
}

if (-not $installed) {
    Write-Host "설치된 것이 없습니다: $InstallDir"
    exit 0
}

if (Test-Path -LiteralPath $InstallDir) { Remove-Item -LiteralPath $InstallDir -Recurse -Force; Write-Host "제거: $InstallDir" }
if (Test-Path -LiteralPath $Backup) { Remove-Item -LiteralPath $Backup -Force; Write-Host "제거: $Backup" }
Remove-IfEmpty $BackupDir
Remove-IfEmpty $Root
Write-Host "팁 전용 엔진(ccstatusline)도 함께 지웠습니다. 전역 ccstatusline 은 건드리지 않았습니다"
exit 0
