<#
.SYNOPSIS
  statusline-3line 설치 — Claude Code 아래 status line 을 3줄(ccstatusline)로 바꾼다.

.DESCRIPTION
  1. 사전조건: node · npm 이 없으면 FAIL 후 exit 1 (아무것도 바꾸지 않음)
  2. 남의 파일 보호: 설치 폴더의 ccstatusline-ctx.ps1 에 이 팁 표식이 없으면 exit 2 (-Force 로만 덮음)
  3. ccstatusline 이 없으면 npm i -g ccstatusline@2.2.19, 있으면 그대로 쓰고 버전만 출력
  4. 배치: $K\cc-starter-tips\statusline-3line\ 에 ctx 위젯 + ccstatusline 설정(자리표시를 절대경로로)
  5. 백업: 첫 설치 때만 $K\cc-starter-tips\backup\statusline-3line.json 에 기존 statusLine 값
  6. $K\settings.json 의 statusLine 키만 바꾼다(merge-settings.mjs — 다른 키는 그대로)
  7. verify.ps1 로 PASS/FAIL 4개
  $K = -ConfigDir, 없으면 $env:CLAUDE_CONFIG_DIR, 없으면 ~/.claude
  팁 폴더 안 파일만 참조한다 — 플러그인 캐시에는 팁 폴더만 복사되므로 저장소 루트 scripts/ 를 부르지 않는다.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1 -ConfigDir D:\test-claude-home
#>
param(
    [string]$ConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' }),
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding

$Tip = 'statusline-3line'
$Marker = "cc-starter-tips:$Tip"
$Pin = 'ccstatusline@2.2.19'
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$TipRoot = Split-Path $PSScriptRoot -Parent
$Files = Join-Path $TipRoot 'files'
$InstallDir = Join-Path $ConfigDir "cc-starter-tips\$Tip"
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

function Get-CcVersion([string]$ShimPath) {
    $pkg = Join-Path (Split-Path $ShimPath -Parent) 'node_modules\ccstatusline\package.json'
    if (-not (Test-Path -LiteralPath $pkg)) { return "(버전 확인 불가: $pkg 없음)" }
    return [string]((Get-Content -LiteralPath $pkg -Raw -Encoding UTF8 | ConvertFrom-Json).version)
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

# 3. ccstatusline
$cc = Get-Command ccstatusline -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $cc) {
    Write-Host "ccstatusline 없음 → npm i -g $Pin"
    Invoke-Native { & npm i -g $Pin }
    if ($LASTEXITCODE -ne 0) { Fail "npm i -g $Pin 실패(exit $LASTEXITCODE) — 네트워크 · 사내 프록시를 확인하세요" 1 }
    $cc = Get-Command ccstatusline -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cc) { Fail "npm 설치 뒤에도 ccstatusline 을 찾지 못했습니다 — 'npm prefix -g' 폴더가 PATH 에 있는지 확인한 뒤 새 창에서 다시 실행하세요" 1 }
}
Write-Host "ccstatusline $(Get-CcVersion $cc.Source) — $($cc.Source)"

# 4. 배치
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Copy-Item -LiteralPath (Join-Path $Files 'ccstatusline-ctx.ps1') -Destination $CtxDst -Force
Write-Host "설치: $CtxDst"
Invoke-Native { & node (Join-Path $PSScriptRoot 'render-config.mjs') (Join-Path $Files 'ccstatusline-settings.template.json') $CfgDst $CtxDst }
if ($LASTEXITCODE -ne 0) { Fail "ccstatusline 설정을 만들지 못했습니다 — settings.json 은 바꾸지 않았습니다" 1 }

# 5 · 6. 백업 + statusLine 키만 병합
Invoke-Native { & node (Join-Path $PSScriptRoot 'merge-settings.mjs') install $Settings $Backup $CfgDst }
if ($LASTEXITCODE -ne 0) { Fail "settings.json 병합 실패 — 위 메시지를 확인하세요" 1 }

# 7. 검증
& (Join-Path $PSScriptRoot 'verify.ps1') -ConfigDir $ConfigDir
exit $LASTEXITCODE
