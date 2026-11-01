<#
.SYNOPSIS
  statusline-3line 검증 — 항목마다 `PASS verify-N` 또는 `FAIL verify-N: <실제>` 를 찍고, 하나라도 FAIL 이면 exit 1.
  판정은 이 리터럴로 한다(빈 출력 · exit 0 을 성공으로 읽지 않는다).

.DESCRIPTION
  샘플은 cmd 의 < 리디렉션으로 넘긴다 — PowerShell 파이프는 콘솔 코드페이지 65001 에서 BOM 을 붙여 ccstatusline 의 JSON 파싱이 깨진다
  verify-1  설치된 ccstatusline 설정의 ctx 위젯 명령을 cmd /d /s /c 로 그대로 실행 + files\sample-input.json → 'Ctx Used: 42.0%'
  verify-2  팁 전용 엔진(engine\…\ccstatusline.js)으로 같은 샘플 렌더링 → 'Ctx Used:' 가 들어 있음 (공백은 NBSP 로 나온다)
  verify-3  $K\settings.json 의 statusLine.command == node "<엔진>" --config "<설치된 설정>"
  verify-4  설치된 ccstatusline 설정 앞 3바이트가 UTF-8 BOM 이 아님
  BOM 이 있으면 verify-2 를 돌리지 않는다 — ccstatusline 이 그 파일을 기본값으로 덮어쓴다.
#>
param(
    [string]$ConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' })
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding

$Tip = 'statusline-3line'
$CtxLiteral = 'Ctx Used: 42.0%'
$ConfigDir = [IO.Path]::GetFullPath($ConfigDir)
$TipRoot = Split-Path $PSScriptRoot -Parent
$Sample = Join-Path $TipRoot 'files\sample-input.json'
$InstallDir = Join-Path $ConfigDir "cc-starter-tips\$Tip"
$CfgPath = Join-Path $InstallDir 'ccstatusline-settings.json'
$EngineJs = Join-Path $InstallDir 'engine\node_modules\ccstatusline\dist\ccstatusline.js'
$Settings = Join-Path $ConfigDir 'settings.json'
$Ansi = "$([char]27)\[[0-9;]*m"

$script:Failed = 0
function Check([string]$Id, [bool]$Ok, [string]$Actual) {
    if ($Ok) { Write-Host "PASS $Id" } else { Write-Host "FAIL ${Id}: $Actual"; $script:Failed++ }
}

function Invoke-Native([scriptblock]$Block) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Block } finally { $ErrorActionPreference = $prev }
}

function Clean([object[]]$Lines) {
    $text = (@($Lines) | ForEach-Object { [string]$_ }) -join "`n"
    return (($text -replace $Ansi, '') -replace [char]0xA0, ' ').Trim()
}

$hasCfg = Test-Path -LiteralPath $CfgPath
$hasBom = $false
if ($hasCfg) {
    $head = [IO.File]::ReadAllBytes($CfgPath) | Select-Object -First 3
    $hasBom = ($head.Count -eq 3 -and $head[0] -eq 0xEF -and $head[1] -eq 0xBB -and $head[2] -eq 0xBF)
}

# verify-1 — ctx 위젯 명령 그대로
if (-not $hasCfg) {
    Check 'verify-1' $false "설정 없음 $CfgPath"
} else {
    $cfg = Get-Content -LiteralPath $CfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $ctxCmd = @($cfg.lines | ForEach-Object { $_ } | Where-Object { $_.id -eq '7' } | ForEach-Object { $_.commandPath })
    if ($ctxCmd.Count -ne 1 -or [string]::IsNullOrEmpty($ctxCmd[0])) {
        Check 'verify-1' $false "위젯 7 commandPath 를 찾지 못함 $CfgPath"
    } else {
        $out = Invoke-Native { & cmd.exe /d /s /c ($ctxCmd[0] + ' < "' + $Sample + '"') }
        $got = Clean $out
        Check 'verify-1' ($got -eq $CtxLiteral) "기대 '$CtxLiteral' · 실제 '$got' · 명령 $($ctxCmd[0])"
    }
}

# verify-2 — ccstatusline 3줄 렌더링
if (-not $hasCfg) {
    Check 'verify-2' $false "설정 없음 $CfgPath"
} elseif ($hasBom) {
    Check 'verify-2' $false "건너뜀 — 설정에 BOM 이 있어 ccstatusline 을 돌리면 기본값으로 덮어씀"
} elseif (-not (Test-Path -LiteralPath $EngineJs)) {
    Check 'verify-2' $false "팁 전용 엔진 없음 $EngineJs — install.ps1 을 다시 실행하세요"
} else {
    $prevDir = $env:CLAUDE_CONFIG_DIR
    $env:CLAUDE_CONFIG_DIR = $ConfigDir
    try { $out = Invoke-Native { & cmd.exe /d /s /c ('node "' + $EngineJs + '" --config "' + $CfgPath + '" < "' + $Sample + '"') } }
    finally { $env:CLAUDE_CONFIG_DIR = $prevDir }
    $got = Clean $out
    $short = if ($got.Length -gt 300) { $got.Substring(0, 300) + '…' } else { $got }
    Check 'verify-2' ($got -match 'Ctx Used:') "'Ctx Used:' 없음 · 실제 '$short'"
}

# verify-3 — settings.json statusLine
$expected = 'node "' + $EngineJs + '" --config "' + $CfgPath + '"'
if (-not (Test-Path -LiteralPath $Settings)) {
    Check 'verify-3' $false "settings.json 없음 $Settings"
} else {
    $actual = Clean (Invoke-Native { & node (Join-Path $PSScriptRoot 'merge-settings.mjs') get $Settings })
    $code = $LASTEXITCODE
    Check 'verify-3' ($code -eq 0 -and $actual -eq $expected) "기대 '$expected' · 실제 '$actual' (exit $code)"
}

# verify-4 — 설정 BOM 없음
if (-not $hasCfg) {
    Check 'verify-4' $false "설정 없음 $CfgPath"
} else {
    Check 'verify-4' (-not $hasBom) "BOM 있음 $CfgPath"
}

if ($script:Failed -gt 0) { exit 1 }
exit 0
