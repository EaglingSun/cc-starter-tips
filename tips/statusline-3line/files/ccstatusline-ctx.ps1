# cc-starter-tips:statusline-3line - placed by tips/statusline-3line/scripts/install.ps1 (remove with uninstall.ps1)
# ccstatusline custom-command widget: threshold-colored "Ctx Used: NK" (tokens)
# stdin: Claude Code session JSON (ccstatusline pipes context.data here).
# Thresholds: <300K green, <500K yellow, <700K red, >=700K bright red (30/50/70% of 1M).
# NOTE: $([char]27) for ESC - Windows PowerShell 5.1 has no `e escape.
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$e = [char]27
$raw = $null
try {
    if (-not [Console]::IsInputRedirected) { exit 0 }
    # Read stdin as UTF-8 bytes directly - [Console]::In decodes with the OEM
    # codepage (cp949), mangling Korean payload strings (e.g. session_name)
    # and breaking ConvertFrom-Json.
    $reader = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), [System.Text.Encoding]::UTF8)
    $raw = $reader.ReadToEnd()
} catch { exit 0 }
if ([string]::IsNullOrWhiteSpace($raw)) { exit 0 }

$data = $null
try { $data = $raw | ConvertFrom-Json } catch { exit 0 }

# Tokens in context (input + cache), not a percentage: Claude Code's
# used_percentage follows the auto-compact window (auto = 400K), so it is
# not used here. Local edit: reinstalling the tip (install.ps1 -Force)
# overwrites this file.
$used = $null
try {
    $cu = $data.context_window.current_usage
    if ($cu) {
        $used = [double]$cu.input_tokens `
              + [double]$cu.cache_creation_input_tokens `
              + [double]$cu.cache_read_input_tokens
    }
} catch {}
if ($null -eq $used -or $used -le 0) {
    try { $used = [double]$data.context_window.total_input_tokens } catch {}
}
# No API response yet (or right after /compact): show nothing, as before.
if ($null -eq $used -or $used -le 0) { exit 0 }

# Colors: 30/50/70% of a 1M window.
if     ($used -lt 300000) { $col = "$e[32m" }   # green
elseif ($used -lt 500000) { $col = "$e[33m" }   # yellow
elseif ($used -lt 700000) { $col = "$e[31m" }   # red
else                      { $col = "$e[91m" }   # bright red

$reset = "$e[0m"
# Floor, so the number never reads past a color threshold (299,999 -> 299K green).
$txt   = "{0:F0}K" -f [Math]::Floor($used / 1000)
Write-Output "${col}Ctx Used: ${txt}${reset}"
