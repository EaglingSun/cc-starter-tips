<#
.SYNOPSIS
  statusline-3line 설치 — Claude Code 아래 status line 을 3줄(ccstatusline)로 바꾼다.

.DESCRIPTION
  1. 사전조건: node · npm 이 없으면 FAIL 후 exit 1 (아무것도 바꾸지 않음)
  2. 남의 파일 보호: 설치 폴더의 ccstatusline-ctx.ps1 에 이 팁 표식이 없으면 exit 2 (-Force 로만 덮음)
  3. 팁 전용 엔진: $K\cc-starter-tips\statusline-3line\engine\ 에 ccstatusline@2.2.33 을 받는다(이미 같은 판이면 건너뜀).
     전역 ccstatusline 은 설치 · 변경하지 않는다 — 다른 판이 깔려 있어도 이 팁은 자기 사본만 쓴다
  4. 배치: 같은 폴더에 ctx 위젯 + ccstatusline 설정(자리표시를 절대경로로)
  5. 백업: 첫 설치 때만 $K\cc-starter-tips\backup\statusline-3line.json 에 기존 statusLine 값
  6. $K\settings.json 의 statusLine 키만 바꾼다(merge-settings.mjs — 다른 키는 그대로)
  7. verify.ps1 로 PASS/FAIL 4개
  $K = -ConfigDir, 없으면 $env:CLAUDE_CONFIG_DIR, 없으면 ~/.claude
  팁 폴더 안 파일만 참조한다 — 플러그인 캐시에는 팁 폴더만 복사되므로 저장소 루트 scripts/ 를 부르지 않는다.

.PARAMETER Package
  npm 이 받을 대상. 기본 ccstatusline@2.2.33. 인터넷이 막힌 PC 는 미리 받아 둔 tgz 경로를 준다(판은 2.2.33 이어야 함).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1 -ConfigDir D:\test-claude-home
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1 -Package D:\offline\ccstatusline-2.2.33.tgz
#>
param(
    [string]$ConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' }),
    [string]$Package = 'ccstatusline@2.2.33',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding

$Tip = 'statusline-3line'
$Marker = "cc-starter-tips:$Tip"
$PinVersion = '2.2.33'
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$TipRoot = Split-Path $PSScriptRoot -Parent
$Files = Join-Path $TipRoot 'files'
$InstallDir = Join-Path $ConfigDir "cc-starter-tips\$Tip"
$EngineDir = Join-Path $InstallDir 'engine'
$EnginePkg = Join-Path $EngineDir 'node_modules\ccstatusline\package.json'
$EngineJs = Join-Path $EngineDir 'node_modules\ccstatusline\dist\ccstatusline.js'
$CtxDst = Join-Path $InstallDir 'ccstatusline-ctx.ps1'
$CfgDst = Join-Path $InstallDir 'ccstatusline-settings.json'
$Backup = Join-Path $ConfigDir "cc-starter-tips\backup\$Tip.json"
$Settings = Join-Path $ConfigDir 'settings.json'

function Fail([string]$Message, [int]$Code) {
    Write-Host "FAIL install: $Message"
    exit $Code
}

function Invoke-Native([scriptblock]$Block) {
    # 네이티브 명령의 stderr 경고가 Stop 으로 승격되지 않게 이 블록에서만 Continue
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Block } finally { $ErrorActionPreference = $prev }
}

function Get-EngineVersion {
    if (-not (Test-Path -LiteralPath $EnginePkg)) { return $null }
    return [string]((Get-Content -LiteralPath $EnginePkg -Raw -Encoding UTF8 | ConvertFrom-Json).version)
}

Write-Host "대상 설정 폴더: $ConfigDir"

# 1. 사전조건
if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Fail "node / npm 이 없습니다 — 저장소 루트 시작하기.md 의 「Node.js 설치」를 먼저 하세요. 아무것도 바꾸지 않았습니다" 1
}

# 2. 남의 파일은 덮지 않는다
if ((Test-Path -LiteralPath $CtxDst) -and -not $Force) {
    if (-not ((Get-Content -LiteralPath $CtxDst -Raw -Encoding UTF8) -match [regex]::Escape($Marker))) {
        Fail "이미 다른 파일이 있습니다: $CtxDst — 확인 뒤 -Force 로 덮거나 -ConfigDir 를 바꾸세요" 2
    }
}

# 3. 팁 전용 엔진(ccstatusline 2.2.33) — 전역은 건드리지 않는다
if ((Get-EngineVersion) -eq $PinVersion -and (Test-Path -LiteralPath $EngineJs)) {
    Write-Host "엔진: 이미 있음 — 다시 받지 않음"
} else {
    Write-Host "엔진 받기: npm install --prefix $EngineDir $Package"
    Invoke-Native { & npm install --prefix $EngineDir $Package --no-audit --no-fund --prefer-offline }
    if ($LASTEXITCODE -ne 0) { Fail "npm install 실패(exit $LASTEXITCODE) — 네트워크 · 사내 프록시를 확인하거나 -Package 로 tgz 를 주세요. settings.json 은 바꾸지 않았습니다" 1 }
    $got = Get-EngineVersion
    if ($got -ne $PinVersion -or -not (Test-Path -LiteralPath $EngineJs)) {
        Fail "엔진이 ccstatusline $PinVersion 이 아닙니다(받은 판: $got · $EngineJs) — settings.json 은 바꾸지 않았습니다" 1
    }
}
Write-Host "ccstatusline $(Get-EngineVersion) (팁 전용 사본) — $EngineDir"

# 4. 배치
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Copy-Item -LiteralPath (Join-Path $Files 'ccstatusline-ctx.ps1') -Destination $CtxDst -Force
Write-Host "설치: $CtxDst"
Invoke-Native { & node (Join-Path $PSScriptRoot 'render-config.mjs') (Join-Path $Files 'ccstatusline-settings.template.json') $CfgDst $CtxDst }
if ($LASTEXITCODE -ne 0) { Fail "ccstatusline 설정을 만들지 못했습니다 — settings.json 은 바꾸지 않았습니다" 1 }

# 5 · 6. 백업 + statusLine 키만 병합
Invoke-Native { & node (Join-Path $PSScriptRoot 'merge-settings.mjs') install $Settings $Backup $CfgDst $EngineJs }
if ($LASTEXITCODE -ne 0) { Fail "settings.json 병합 실패 — 위 메시지를 확인하세요" 1 }

# 7. 검증
& (Join-Path $PSScriptRoot 'verify.ps1') -ConfigDir $ConfigDir
exit $LASTEXITCODE
