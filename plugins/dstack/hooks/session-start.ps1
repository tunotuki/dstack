param([string] $Runtime)
$ErrorActionPreference = 'Stop'

function ReadHookFile([string] $name) {
    [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot $name), [System.Text.Encoding]::UTF8)
}

# -ccontains, -ceq, and EndsWith(string) compare by culture, which skips
# zero-width characters, so sheet text is compared ordinally, as sh and awk
# compare bytes. The runtime argument comes from the caller, not the sheet.
function HasOrdinal([string[]] $list, [string] $item) {
    $null -ne $list -and [Array]::IndexOf($list, $item) -ge 0
}

# The caller passes the runtime name, as for session-start.sh. dstack ships to
# Claude Code only. Claude Code runs session-start.sh through Git Bash; this
# script is the native Windows PowerShell equivalent, kept in step with it and
# tested on a Windows runner.
if (-not 'claude'.Equals($Runtime, [System.StringComparison]::Ordinal)) {
    [Console]::Error.WriteLine("session-start.ps1: unknown runtime '$Runtime' (expected claude)")
    exit 2
}
$sheetRoot = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $env:USERPROFILE '.claude' }
$sheet = Join-Path $sheetRoot 'dstack-models.md'
# A sheet committed with the project replaces the user's in that project.
if ($env:CLAUDE_PROJECT_DIR) {
    $projectRoot = $env:CLAUDE_PROJECT_DIR
    $top = $null
    try { $top = (& git -C $env:CLAUDE_PROJECT_DIR rev-parse --show-toplevel 2>$null) } catch { }
    if ($LASTEXITCODE -eq 0 -and $top) { $projectRoot = $top }
    $projectSheet = Join-Path (Join-Path $projectRoot '.claude') 'dstack-models.md'
    if (Test-Path -LiteralPath $projectSheet -PathType Leaf) { $sheet = $projectSheet }
}

# A missing, unreadable, or undecodable sheet leaves $sheetLines null and the
# hook on, as session-start.sh does.
$sheetLines = $null
if (Test-Path -LiteralPath $sheet -PathType Leaf) {
    try {
        $bytes = [System.IO.File]::ReadAllBytes($sheet)
        # Windows PowerShell 5.1's `>` writes UTF-16 LE with a byte-order mark.
        # The decoder throws where iconv in read-sheet.sh fails: on an odd byte
        # count or an unpaired surrogate.
        $encoding = if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) { [System.Text.UnicodeEncoding]::new($false, $false, $true) } else { [System.Text.UTF8Encoding]::new($false) }
        $sheetLines = ($encoding.GetString($bytes) -replace '^\uFEFF', '') -split "`n" | ForEach-Object { $_ -replace "`r$", '' }
    } catch { }
}
if ('off'.Equals($env:DSTACK_SESSION_HOOK, [System.StringComparison]::Ordinal) -or (HasOrdinal $sheetLines 'session hook: off')) {
    exit 0
}

# The approval mode, as in session-start.sh: DSTACK_APPROVAL_MODE when it is
# not empty, else the sheet's first line that starts with `approval mode:`,
# else judgment-only. Only the exact value `judgment-only` selects it; any
# other value selects confirm-each, the stricter mode.
$mode = $env:DSTACK_APPROVAL_MODE
if (-not $mode) {
    $line = $null
    if ($null -ne $sheetLines) {
        $line = $sheetLines | Where-Object { $_.StartsWith('approval mode:', [System.StringComparison]::Ordinal) } | Select-Object -First 1
    }
    $mode = if ($null -eq $line -or 'approval mode: judgment-only'.Equals($line, [System.StringComparison]::Ordinal)) { 'judgment-only' } else { 'confirm-each' }
}
$modeFile = if ('judgment-only'.Equals($mode, [System.StringComparison]::Ordinal)) { 'approval-judgment-only.md' } else { 'approval-confirm-each.md' }

[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::Write((ReadHookFile 'session-start-context.md') + "`n" + (ReadHookFile $modeFile))
