# scripts/lib/git.ps1 - check-share.ps1 / check-tips.ps1 shared helpers (dot-sourced).
# git output is read as raw bytes and decoded as UTF-8 here, so Korean paths and contents
# survive regardless of the console code page (949 / 65001). Paths come from `-z` (NUL separated).

$script:Utf8 = New-Object System.Text.UTF8Encoding($false)

function ConvertTo-ProcessArg([string]$s) {
    if ($s -ne '' -and $s -notmatch '[\s"]') { return $s }
    return '"' + (($s -replace '(\\*)"', '$1$1\"') -replace '(\\+)$', '$1$1') + '"'
}

# Runs git and returns { Code, Bytes, Err }. Throws on a non-zero exit unless -AllowFail.
function Invoke-GitRaw([string[]]$GitArgs, [switch]$AllowFail) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'git'
    $psi.Arguments = (@('-c', 'core.quotepath=off') + $GitArgs | ForEach-Object { ConvertTo-ProcessArg $_ }) -join ' '
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = (Get-Location).ProviderPath
    $p = [System.Diagnostics.Process]::Start($psi)
    $errTask = $p.StandardError.ReadToEndAsync()
    $ms = New-Object System.IO.MemoryStream
    $p.StandardOutput.BaseStream.CopyTo($ms)
    $p.WaitForExit()
    $err = $errTask.Result
    if ($p.ExitCode -ne 0 -and -not $AllowFail) {
        throw "git $($GitArgs -join ' ') failed (exit $($p.ExitCode)): $($err.Trim())"
    }
    return [pscustomobject]@{ Code = $p.ExitCode; Bytes = $ms.ToArray(); Err = $err }
}

function Get-GitText([string[]]$GitArgs) {
    return $script:Utf8.GetString((Invoke-GitRaw $GitArgs).Bytes)
}

# NUL separated output (-z) -> string[] (empty entries dropped)
function Get-GitZList([string[]]$GitArgs) {
    $text = Get-GitText $GitArgs
    return @($text.Split([char]0) | Where-Object { $_ -ne '' })
}

# Paths in the index (= the tree the next commit records), unique, repo-relative with '/'
function Get-IndexPaths {
    $seen = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($p in (Get-GitZList @('ls-files', '-z'))) { [void]$seen.Add($p) }
    return @($seen)
}

# Blob bytes of <spec> (":path" = index, "HEAD:path", "<sha>"); $null when it does not exist
function Get-BlobBytes([string]$Spec) {
    $r = Invoke-GitRaw @('cat-file', 'blob', $Spec) -AllowFail
    if ($r.Code -ne 0) { return $null }
    return $r.Bytes
}

function ConvertFrom-Utf8Bytes([byte[]]$Bytes) {
    $text = $script:Utf8.GetString($Bytes)
    if ($text.Length -gt 0 -and $text[0] -eq [char]0xFEFF) { $text = $text.Substring(1) }
    return $text
}

function Test-GitHead {
    return (Invoke-GitRaw @('rev-parse', '--verify', '-q', 'HEAD') -AllowFail).Code -eq 0
}
