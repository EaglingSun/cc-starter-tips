<#
.SYNOPSIS
  공개 전 검사 — 커밋 · zip 에 개인 경로 · 키 · 토큰 · 이메일 · 비공개 금지어가 들어가지 않게 막는다.

.DESCRIPTION
  읽는 것 (모드)
    (기본)         index 전체 = 다음 커밋이 기록할 트리. 작업 트리가 아니라 index 내용을 읽는다. pre-commit 이 이 모드로 돈다.
    -Path <폴더>   폴더 안 파일 전부 (zip 을 풀어 재검사할 때). .git 폴더는 제외.
    -History       모든 리비전의 blob. 커밋 작성자 · 메시지 메타는 보지 않는다.
  -Strict          비공개 금지어 파일이 없거나 항목이 0개면 실패. scripts/reviewed-images.txt(sha256)에 없는
                   이미지 · 바이너리가 있으면 실패. zip 빌드는 항상 이 모드.
  -DenyFile        비공개 금지어 파일. 기본 %USERPROFILE%\.cc-starter-tips\denylist.txt (저장소 밖 —
                   목록을 저장소에 넣으면 그 자체가 유출이다). 한 줄 한 단어 · # 주석 · 대소문자 무시 리터럴.

  출력   정상 `check-share: scanned N files, 0 hits` · 위반 `HIT <경로>:<행> <규칙>` (행 0 = 파일 자체 · 경로)
         금지어 원문은 출력하지 않는다 — 규칙명 private#<번호> 만, 경로에 든 금지어는 *** 로 가린다.
  종료   0 통과 · 1 위반 또는 검사 불가(대상 0개 · 읽기 실패 · strict 인데 금지어 없음)

  자기 검출 방지는 정규식 표기로 한다(예: 키 접두를 sk-an[t]- 로) — 파일 단위 제외 목록은 두지 않는다.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check-share.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check-share.ps1 -Strict -Path dist\unzipped\cc-starter-tips
#>
param(
    [string]$Path,
    [switch]$History,
    [switch]$Strict,
    [string]$DenyFile = (Join-Path $env:USERPROFILE '.cc-starter-tips\denylist.txt')
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
. (Join-Path $PSScriptRoot 'lib\git.ps1')

$IgnoreCase = [System.Text.RegularExpressions.RegexOptions]::IgnoreCase
$ImageExt = @('.png', '.jpg', '.jpeg', '.gif', '.webp')

# 일반 패턴 (저장소 안). 자리표시 <…> · %USERNAME% · $env: 로 시작하는 사용자 폴더는 허용.
$Rules = @(
    @{ Name = 'home-path'; Re = [regex]'(?i)(?<![A-Za-z])[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)(?![<%$]|Public\b|Default\b|All Users\b)[^\\/\s"''<>`*|]+' }
    @{ Name = 'home-path'; Re = [regex]'(?i)(?<![\w.~])/[a-z]/Users/(?![<%$]|Public\b|Default\b)[^/\s"''<>`*|]+' }
    @{ Name = 'anthropic-key'; Re = [regex]'sk-an[t]-' }
    @{ Name = 'token'; Re = [regex]'(?i)(?:access|refresh)_?[t]oken' }
    # TLD 는 영문 2자 이상 — 단순 정규식은 ccstatusline@2.2.19 같은 npm 버전 지정을 이메일로 오탐한다 (R1-04)
    @{ Name = 'email'; Re = [regex]'[A-Za-z0-9._%+-]+@(?!example\.com\b)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}' }
    @{ Name = 'workspace-url'; Re = [regex]'(?i)https?://(?!api\.)[a-z0-9-]+\.slack\.com' }
    @{ Name = 'workspace-url'; Re = [regex]'(?i)https?://(?:www\.)?notion\.(?:so|site)/[^\s)"''>]+|https?://[a-z0-9-]+\.notion\.site' }
)

function Write-Out([string]$m) { [Console]::Out.WriteLine($m) }
function Write-Err([string]$m) { [Console]::Error.WriteLine($m) }

function Read-DenyWords([string]$File) {
    if (-not (Test-Path -LiteralPath $File -PathType Leaf)) { return $null }
    $words = @()
    foreach ($line in [System.IO.File]::ReadAllLines($File, $script:Utf8)) {
        $t = $line.Trim()
        if ($t -eq '' -or $t.StartsWith('#')) { continue }
        $words += $t
    }
    return , $words
}

function Read-ReviewedList([byte[]]$Bytes) {
    $set = New-Object 'System.Collections.Generic.HashSet[string]'
    if ($null -eq $Bytes) { return , $set }
    foreach ($line in ((ConvertFrom-Utf8Bytes $Bytes) -split "`r?`n")) {
        $t = $line.Trim().ToLowerInvariant()
        if ($t -match '^[0-9a-f]{64}$') { [void]$set.Add($t) }
    }
    return , $set
}

function Get-Sha256([byte[]]$Bytes) {
    $h = [System.Security.Cryptography.SHA256]::Create().ComputeHash($Bytes)
    return (($h | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Test-Binary([byte[]]$Bytes) {
    $n = [Math]::Min($Bytes.Length, 8000)
    for ($i = 0; $i -lt $n; $i++) { if ($Bytes[$i] -eq 0) { return $true } }
    return $false
}

$script:Hits = 0
$script:Private = @()

function Hide-Private([string]$Text) {
    foreach ($p in $script:Private) { $Text = $p.Re.Replace($Text, '***') }
    return $Text
}

function Add-Hit([string]$Where, [int]$Line, [string]$Rule, [string]$Suffix = '') {
    $script:Hits++
    Write-Out ("HIT {0}:{1} {2}{3}" -f (Hide-Private $Where), $Line, $Rule, $Suffix)
}

# 한 파일 검사: 경로(행 0) → 파일 종류 → 내용(행 단위)
function Test-Item([string]$RelPath, [byte[]]$Bytes, $Reviewed, [string]$Suffix = '') {
    $all = $Rules + $script:Private
    foreach ($r in $all) { if ($r.Re.IsMatch($RelPath)) { Add-Hit $RelPath 0 $r.Name $Suffix } }
    $leaf = ($RelPath -split '/')[-1]
    if ($leaf -ieq '.credentials.json') { Add-Hit $RelPath 0 'credentials-file' $Suffix }

    $ext = [System.IO.Path]::GetExtension($leaf).ToLowerInvariant()
    $isImage = $ImageExt -contains $ext
    if ($isImage -or (Test-Binary $Bytes)) {
        $kind = if ($isImage) { 'image' } else { 'binary' }
        if ($Strict) {
            if (-not $Reviewed.Contains((Get-Sha256 $Bytes))) { Add-Hit $RelPath 0 "unreviewed-$kind" $Suffix }
        } else {
            Write-Err ("NOTE {0}: {1} is not text-scanned (-Strict checks scripts/reviewed-images.txt)" -f (Hide-Private $RelPath), $kind)
        }
        return
    }

    $lines = (ConvertFrom-Utf8Bytes $Bytes) -split "`r?`n"
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $line = $lines[$i]
        if ($line -eq '') { continue }
        foreach ($r in $all) { if ($r.Re.IsMatch($line)) { Add-Hit $RelPath ($i + 1) $r.Name $Suffix } }
    }
}

try {
    # --- 비공개 금지어 ---------------------------------------------------------------
    $words = Read-DenyWords $DenyFile
    if ($null -eq $words -or $words.Count -eq 0) {
        if ($Strict) {
            Write-Err "ERROR private denylist missing or empty (-Strict): $DenyFile"
            Write-Out "check-share: FAILED - private denylist missing or empty (-Strict)"
            exit 1
        }
        Write-Err "WARN private denylist missing — 일반 패턴만 검사함 ($DenyFile)"
    } else {
        $n = 0
        $script:Private = @($words | ForEach-Object {
                $n++
                @{ Name = "private#$n"; Re = New-Object System.Text.RegularExpressions.Regex([regex]::Escape($_), $IgnoreCase) }
            })
    }

    $scanned = 0
    if ($Path) {
        # --- 폴더 모드 ---------------------------------------------------------------
        $root = (Resolve-Path -LiteralPath $Path).ProviderPath.TrimEnd('\', '/')
        $files = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force |
                Where-Object { $_.FullName.Substring($root.Length + 1) -notmatch '^\.git([\\/]|$)' })
        if ($files.Count -eq 0) { Write-Err "ERROR no files to scan in $root"; Write-Out 'check-share: FAILED - no files'; exit 1 }
        $listFile = Join-Path $root 'scripts\reviewed-images.txt'
        $reviewed = Read-ReviewedList $(if (Test-Path -LiteralPath $listFile) { [System.IO.File]::ReadAllBytes($listFile) } else { $null })
        foreach ($f in $files) {
            $rel = $f.FullName.Substring($root.Length + 1).Replace('\', '/')
            Test-Item $rel ([System.IO.File]::ReadAllBytes($f.FullName)) $reviewed
            $scanned++
        }
        $unit = 'files'
    } else {
        # --- git 모드 ----------------------------------------------------------------
        $hp = Invoke-GitRaw @('config', '--get', 'core.hooksPath') -AllowFail
        if ($hp.Code -ne 0 -or (ConvertFrom-Utf8Bytes $hp.Bytes).Trim() -ne 'scripts/hooks') {
            Write-Err 'WARN core.hooksPath is not scripts/hooks — pre-commit 검사가 꺼져 있다 (git config core.hooksPath scripts/hooks)'
        }
        $paths = @(Get-IndexPaths)
        $reviewed = Read-ReviewedList $(if ($paths -contains 'scripts/reviewed-images.txt') { Get-BlobBytes ':scripts/reviewed-images.txt' } else { $null })

        if ($History) {
            $revs = @((Get-GitText @('rev-list', '--all')) -split "`n" | Where-Object { $_.Trim() -ne '' })
            if ($revs.Count -eq 0) { Write-Err 'ERROR no revisions to scan'; Write-Out 'check-share: FAILED - no files'; exit 1 }
            $blobs = [ordered]@{}
            foreach ($rev in $revs) {
                foreach ($entry in (Get-GitZList @('ls-tree', '-r', '-z', $rev.Trim()))) {
                    $tab = $entry.IndexOf("`t")
                    $meta = $entry.Substring(0, $tab) -split ' '
                    if ($meta[1] -ne 'blob') { continue }
                    if (-not $blobs.Contains($meta[2])) { $blobs[$meta[2]] = $entry.Substring($tab + 1) }
                }
            }
            foreach ($sha in $blobs.Keys) {
                $bytes = Get-BlobBytes $sha
                if ($null -eq $bytes) { Write-Err "ERROR cannot read blob $sha"; exit 1 }
                Test-Item $blobs[$sha] $bytes $reviewed (" (blob {0})" -f $sha.Substring(0, 7))
                $scanned++
            }
            $unit = "blobs in $($revs.Count) revisions"
        } else {
            if ($paths.Count -eq 0) { Write-Err 'ERROR no files to scan in the index (git add 먼저)'; Write-Out 'check-share: FAILED - no files'; exit 1 }
            foreach ($p in $paths) {
                $bytes = Get-BlobBytes ":$p"
                if ($null -eq $bytes) { Write-Err ("ERROR cannot read {0} from the index" -f (Hide-Private $p)); exit 1 }
                Test-Item $p $bytes $reviewed
                $scanned++
            }
            $unit = 'files'
        }
    }

    Write-Out ("check-share: scanned {0} {1}, {2} hits" -f $scanned, $unit, $script:Hits)
    if ($script:Hits -gt 0) { exit 1 }
    exit 0
} catch {
    Write-Err "ERROR check-share: $($_.Exception.Message)"
    exit 1
}
