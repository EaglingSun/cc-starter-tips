<#
.SYNOPSIS
  팁 구조 · 등록 · 버전 판정 — tips/<이름>/ 마다 아래를 index 내용으로 본다 (tips/_template 제외).

.DESCRIPTION
  1. README.md 필수 절 6개(헤더 줄 그대로): ## 어떤 업무에 · ## 무엇이 좋아졌나 · ## 어떻게 쓰나 · ## 설치 · ## 검증 · ## 되돌리기
  2. .claude-plugin/plugin.json 의 name == 폴더명 · version 있음
  3. .claude-plugin/marketplace.json 에 { name: <이름>, source: "./tips/<이름>" } 로 등록 (반대로 폴더 없는 등록도 문제)
  4. 루트 README.md 목록 표에 tips/<이름>/ 를 가리키는 행
  5. 버전: HEAD 에 있던 팁의 파일이 index 에서 바뀌었는데 plugin.json version 이 HEAD 와 같으면 문제 (HEAD 없음 · 신규 팁은 통과)

  출력   문제마다 `PROBLEM <팁>: <내용>` · 끝에 `check-tips: N tips, M problems`
  종료   0 문제 없음 · 1 문제 있음 또는 검사 불가
#>
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
. (Join-Path $PSScriptRoot 'lib\git.ps1')

$Sections = @('## 어떤 업무에', '## 무엇이 좋아졌나', '## 어떻게 쓰나', '## 설치', '## 검증', '## 되돌리기')
$Market = '.claude-plugin/marketplace.json'

$script:Problems = 0
function Add-Problem([string]$Who, [string]$What) {
    $script:Problems++
    [Console]::Out.WriteLine("PROBLEM ${Who}: $What")
}

function Read-IndexText([string]$RelPath) {
    $b = Get-BlobBytes ":$RelPath"
    if ($null -eq $b) { return $null }
    return ConvertFrom-Utf8Bytes $b
}

function Read-Json([string]$Text, [string]$Who, [string]$File) {
    try { return ($Text | ConvertFrom-Json) } catch { Add-Problem $Who "$File is not valid JSON"; return $null }
}

function Get-Version($Json) {
    if ($null -eq $Json) { return '' }
    $v = $Json.PSObject.Properties['version']
    if ($null -eq $v -or $null -eq $v.Value) { return '' }
    return ([string]$v.Value).Trim()
}

try {
    $paths = @(Get-IndexPaths)
    $tips = @($paths | ForEach-Object { if ($_ -match '^tips/([^/]+)/') { $Matches[1] } } |
            Where-Object { $_ -ne '_template' } | Sort-Object -Unique)
    $hasHead = Test-GitHead

    # --- 등록부 (marketplace) · 루트 README ------------------------------------------------
    $plugins = @()
    $marketText = if ($paths -contains $Market) { Read-IndexText $Market } else { $null }
    if ($null -eq $marketText) {
        Add-Problem '(root)' "$Market missing"
    } else {
        $m = Read-Json $marketText '(root)' $Market
        if ($null -ne $m -and $null -ne $m.plugins) { $plugins = @($m.plugins) }
    }
    $rootReadme = if ($paths -contains 'README.md') { Read-IndexText 'README.md' } else { $null }
    if ($null -eq $rootReadme) { Add-Problem '(root)' 'README.md missing' }
    $rootLines = if ($null -ne $rootReadme) { $rootReadme -split "`r?`n" } else { @() }

    foreach ($t in $tips) {
        $base = "tips/$t"

        # 1. README 필수 절
        $readme = if ($paths -contains "$base/README.md") { Read-IndexText "$base/README.md" } else { $null }
        if ($null -eq $readme) {
            Add-Problem $t 'README.md missing'
        } else {
            $heads = @($readme -split "`r?`n" | ForEach-Object { $_.TrimEnd() })
            foreach ($s in $Sections) { if ($heads -notcontains $s) { Add-Problem $t "README missing section $s" } }
        }

        # 2. plugin.json
        $pj = "$base/.claude-plugin/plugin.json"
        $meta = $null
        if ($paths -notcontains $pj) {
            Add-Problem $t '.claude-plugin/plugin.json missing'
        } else {
            $meta = Read-Json (Read-IndexText $pj) $t 'plugin.json'
            if ($null -ne $meta) {
                if ([string]$meta.name -ne $t) { Add-Problem $t "plugin.json name '$($meta.name)' != folder '$t'" }
                if ((Get-Version $meta) -eq '') { Add-Problem $t 'plugin.json version missing' }
            }
        }

        # 3. marketplace 등록
        if ($null -ne $marketText) {
            $ok = @($plugins | Where-Object { [string]$_.name -eq $t -and ([string]$_.source).TrimEnd('/') -eq "./$base" })
            if ($ok.Count -eq 0) { Add-Problem $t "not registered in $Market (name $t, source ./$base)" }
        }

        # 4. 루트 README 표 행
        if ($null -ne $rootReadme) {
            $rowRe = '^\|.*' + [regex]::Escape("$base/")
            if (-not ($rootLines | Where-Object { $_ -match $rowRe })) { Add-Problem $t "no row in root README.md table ($base/)" }
        }

        # 5. 버전 올림
        if ($hasHead -and $null -ne $meta -and (Invoke-GitRaw @('cat-file', '-e', "HEAD:$pj") -AllowFail).Code -eq 0) {
            $changed = @(Get-GitZList @('diff', '--cached', '--name-only', '-z', 'HEAD', '--', "$base/"))
            if ($changed.Count -gt 0) {
                $headMeta = Read-Json (ConvertFrom-Utf8Bytes (Get-BlobBytes "HEAD:$pj")) $t 'plugin.json (HEAD)'
                $v = Get-Version $meta
                if ($v -ne '' -and $v -eq (Get-Version $headMeta)) {
                    Add-Problem $t "files changed but version $v equals HEAD (bump .claude-plugin/plugin.json version)"
                }
            }
        }
    }

    # 폴더 없는 등록
    foreach ($p in $plugins) {
        if ($tips -notcontains [string]$p.name) { Add-Problem ([string]$p.name) "in marketplace.json but tips/$($p.name)/ missing" }
    }

    [Console]::Out.WriteLine(("check-tips: {0} tips, {1} problems" -f $tips.Count, $script:Problems))
    if ($script:Problems -gt 0) { exit 1 }
    exit 0
} catch {
    [Console]::Error.WriteLine("ERROR check-tips: $($_.Exception.Message)")
    exit 1
}
