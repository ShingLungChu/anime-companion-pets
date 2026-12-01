[CmdletBinding()]
param(
    [ValidateSet('preview', 'doubao', 'gemini', 'grok')]
    [string]$Provider = 'preview',
    [ValidateRange(0, 65535)]
    [int]$Port = 0,
    [switch]$NoBrowser,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$pythonCommand = Get-Command python -ErrorAction Stop
$launcherPath = Join-Path $PSScriptRoot 'start_companion.py'
$launcherArguments = @($launcherPath, '--provider', $Provider, '--port', "$Port")
if ($Check) { $launcherArguments += '--check' }
if ($NoBrowser) { $launcherArguments += '--no-browser' }
& $pythonCommand.Source @launcherArguments
exit $LASTEXITCODE
