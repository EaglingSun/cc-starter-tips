<#
.SYNOPSIS
  my-config-tip 검증 — 항목마다 `PASS verify-N` 또는 `FAIL verify-N: <실제>` 를 찍고, 하나라도 FAIL 이면 exit 1.
  판정은 이 리터럴로 한다(빈 출력 · exit 0 을 성공으로 읽지 않는다).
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
$Target = Join-Path $ConfigDir "cc-starter-tips\$Tip\hello.txt"

$script:Failed = 0
function Check([string]$Id, [bool]$Ok, [string]$Actual) {
    if ($Ok) { Write-Host "PASS $Id" } else { Write-Host "FAIL ${Id}: $Actual"; $script:Failed++ }
}

# verify-1 (예제): 표식 파일이 있고 이 팁이 만든 것이다 — 팁의 확인 항목으로 바꾼다
$exists = Test-Path -LiteralPath $Target
$ours = $exists -and ((Get-Content -LiteralPath $Target -Raw -Encoding UTF8) -match [regex]::Escape($Marker))
Check 'verify-1' $ours $(if (-not $exists) { "없음 $Target" } else { "표식 없음 $Target" })

if ($script:Failed -gt 0) { exit 1 }
exit 0
