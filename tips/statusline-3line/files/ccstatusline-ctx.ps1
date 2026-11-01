# cc-starter-tips:statusline-3line - placed by tips/statusline-3line/scripts/install.ps1 (remove with uninstall.ps1)
# ccstatusline custom-command widget: threshold-colored "Ctx Used: N%"
# stdin: Claude Code session JSON (ccstatusline pipes context.data here).
# Thresholds: <30% green, <50% yellow, <70% red, >=70% bright red.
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

# Prefer explicit used_percentage; fall back to token-count calculation.
$usedPct = $null
try { $usedPct = [double]$data.context_window.used_percentage } catch {}
if ($null -eq $usedPct) {
    try {
        $cu   = $data.context_window.current_usage
        $size = [double]$data.context_window.context_window_size
        if ($cu -and $size -gt 0) {
            $used = [double]$cu.input_tokens `
                  + [double]$cu.cache_creation_input_tokens `
                  + [double]$cu.cache_read_input_tokens
            $usedPct = [Math]::Round($used / $size * 100, 1)
        }
    } catch {}
}
if ($null -eq $usedPct) { exit 0 }

if     ($usedPct -lt 30) { $col = "$e[32m" }   # green
elseif ($usedPct -lt 50) { $col = "$e[33m" }   # yellow
elseif ($usedPct -lt 70) { $col = "$e[31m" }   # red
else                     { $col = "$e[91m" }   # bright red

$reset = "$e[0m"
$txt   = "{0:F1}" -f $usedPct
Write-Output "${col}Ctx Used: ${txt}%${reset}"
