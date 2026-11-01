<#
.SYNOPSIS
  my-config-tip 설치 — 설정형 팁 뼈대(tips/_template/config-tip). 복사한 뒤 「배치」 부분을 팁의 동작으로 바꾼다.

.DESCRIPTION
  - 놓는 곳은 전부 $K\cc-starter-tips\<팁>\ 아래 ($K = -ConfigDir, 없으면 $env:CLAUDE_CONFIG_DIR, 없으면 ~/.claude)
  - 표식(Marker)으로 이 팁이 만든 파일인지 판별한다. 남이 만든 파일은 덮지 않는다(exit 2, -Force 로만 덮음)
  - 팁 폴더 안 파일만 참조한다 — 플러그인 캐시에는 팁 폴더만 복사되므로 저장소 루트 scripts/ 를 부르지 않는다
  - 끝에 verify.ps1 을 불러 PASS/FAIL 로 끝난다
  - 파일 인코딩: .ps1 = UTF-8 BOM · .json/.txt = UTF-8 BOM 없음 (New-Object Text.UTF8Encoding($false))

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

$Tip = 'my-config-tip'
$Marker = "cc-starter-tips:$Tip"
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$InstallDir = Join-Path $ConfigDir "cc-starter-tips\$Tip"
$Target = Join-Path $InstallDir 'hello.txt'

function Fail([string]$Message, [int]$Code) {
    Write-Host "X $Message" -ForegroundColor Red
    exit $Code
}

function Test-Ours([string]$Path) {
    return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8) -match [regex]::Escape($Marker)
}

# 남이 만든 파일은 덮지 않는다
if ((Test-Path -LiteralPath $Target) -and -not (Test-Ours $Target) -and -not $Force) {
    Fail "이미 다른 파일이 있습니다: $Target — 확인 뒤 -Force 로 덮거나 -ConfigDir 를 바꾸세요" 2
}

# --- 배치 (예제: 표식 파일 하나) — 팁의 동작으로 바꾼다 ---------------------------------
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
[IO.File]::WriteAllText($Target, "# $Marker — install.ps1 이 만든 파일. 지우려면 uninstall.ps1`n", (New-Object Text.UTF8Encoding($false)))
Write-Host "설치: $Target"

& (Join-Path $PSScriptRoot 'verify.ps1') -ConfigDir $ConfigDir
exit $LASTEXITCODE
