# One process only. Never changes execution policy, PATH, client config or credentials.
[CmdletBinding(DefaultParameterSetName='Install')]
param(
    [Parameter(ParameterSetName='Check',Mandatory=$true)][switch]$Check,
    [Parameter(ParameterSetName='Build',Mandatory=$true)][string]$BuildOffline,
    [Parameter(ParameterSetName='Install')][Parameter(ParameterSetName='Check')][string]$SkillsDir,
    [Parameter(ParameterSetName='Install')][Parameter(ParameterSetName='Build')][switch]$Offline,
    [Parameter(ParameterSetName='Install')][Parameter(ParameterSetName='Build')][string]$CacheDir
)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies'
$runner = Join-Path $PSScriptRoot 'install.py'
$arguments = @()
if ($SkillsDir) { $arguments += @('--skills-dir', $SkillsDir) }
if ($CacheDir) { $arguments += @('--cache-dir', $CacheDir) }
if ($Check) { $arguments += '--check' }
if ($Offline) { $arguments += '--offline' }
if ($BuildOffline) { $arguments += @('--build-offline', $BuildOffline) }

$candidates = @((Join-Path $runtime 'python\python.exe'))
foreach ($app in @(Get-Command -Name 'python.exe','py.exe' -CommandType Application -All -ErrorAction SilentlyContinue)) {
    if ($app.Source -notmatch '\\WindowsApps\\' -or $app.Name -ieq 'py.exe') {
        $candidates += $app.Source
    }
}
foreach ($exe in ($candidates | Select-Object -Unique)) {
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { continue }
    $opts = @('-I','-B','-X','utf8')
    if ((Split-Path -Leaf $exe) -ieq 'py.exe') { $opts = @('-3') + $opts }
    & $exe @opts -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)'
    if ($LASTEXITCODE -ne 0) { continue }
    & $exe @opts $runner @arguments
    exit $LASTEXITCODE
}
Write-Host 'Python 3.10+ required. Start Codex once or install Python from https://www.python.org/downloads/windows/ with Add to PATH, then try again.' -ForegroundColor Yellow
exit 2
