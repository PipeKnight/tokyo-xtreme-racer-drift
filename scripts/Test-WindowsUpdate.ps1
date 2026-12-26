# Runs the patch step of Run-Windows.ps1 itself, without a disc or build tools: a clean install, then an update from each of the last releases.
# Windows keeps the patched sources of the version before. A released patch that changes makes every update stop with "Could not apply".
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BackendArchive,
    [ValidateRange(1, 50)][int]$Releases = 5,
    [string]$Released,    # one release, such as v1.2.3, instead of the last ones
    [string]$Candidate    # full hash of a commit to update to, instead of this checkout
)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$git = (Get-Command git.exe -CommandType Application | Select-Object -First 1).Source
$work = Join-Path ([IO.Path]::GetTempPath()) ('u' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
[void][IO.Directory]::CreateDirectory($work)
$env:GIT_CEILING_DIRECTORIES = $work
$archive = (Resolve-Path -LiteralPath $BackendArchive).Path

function Expand-Backend([string]$Name) {
    $folder = Join-Path $work $Name
    [void][IO.Directory]::CreateDirectory($folder)
    & "$env:SystemRoot\System32\tar.exe" -xmf $archive -C $folder
    if ($LASTEXITCODE) { throw 'Could not extract the backend.' }
    return (Get-ChildItem -LiteralPath $folder -Directory | Select-Object -First 1).FullName
}

function Get-VersionFiles([string]$Reference, [string]$Name) {
    & $git -C $repository fetch --quiet --depth 1 origin $Reference
    if ($LASTEXITCODE) { throw "Could not fetch $Reference." }
    $folder = Join-Path $work $Name
    & $git -C $repository archive --format=zip "--output=$folder.zip" FETCH_HEAD patches scripts
    if ($LASTEXITCODE) { throw "Could not read $Reference." }
    Expand-Archive -LiteralPath "$folder.zip" -DestinationPath $folder
    return $folder
}

function Test-SameSources([string]$Left, [string]$Right) {
    & $git -c core.autocrlf=false -c core.safecrlf=false diff --no-index --quiet $Left $Right
    return $LASTEXITCODE -eq 0
}

# The variables have the names that the step expects.
function Invoke-PatchStep([string]$root, [string]$backend) {
    $script = [IO.File]::ReadAllText((Join-Path $root 'scripts/Run-Windows.ps1'))
    $start = $script.IndexOf('    # The previous release already has the GPU part of the shared patch.', [StringComparison]::Ordinal)
    $end = $script.IndexOf('    $runnerDirectory = Join-Path $backend', [StringComparison]::Ordinal)
    if ($start -lt 0 -or $end -lt $start) { throw 'The patch step of Run-Windows.ps1 was not found.' }
    $tokens = $errors = $null
    $tree = [Management.Automation.Language.Parser]::ParseInput($script, [ref]$tokens, [ref]$errors)
    if ($errors) { throw "Run-Windows.ps1: $($errors[0].Message)" }
    $helpers = $tree.FindAll({ param($node) $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Get-TxrCommandPath' }, $true)
    $step = (@($helpers | ForEach-Object { $_.Extent.Text }) + $script.Substring($start, $end - $start)) -join "`n"
    $Direct = $false
    & ([ScriptBlock]::Create($step))
}

try {
    $new = $repository
    if ($Candidate) { $new = Get-VersionFiles $Candidate 'new' }
    $clean = Expand-Backend 'clean'
    Invoke-PatchStep $new $clean
    Write-Host 'Clean install: ok'

    if ($Released) {
        $versions = @($Released.TrimStart('v'))
    } else {
        $source = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*Recomp.cs')[0]
        if ([IO.File]::ReadAllText($source.FullName) -notmatch 'const string Version = "([0-9.]+)"') { throw 'The launcher version is missing.' }
        $current = [Version]$Matches[1]
        $tags = @(& $git -C $repository ls-remote --tags --refs origin 'v*')
        if ($LASTEXITCODE) { throw 'Could not read the released versions.' }
        $versions = @($tags | ForEach-Object { if ($_ -match 'refs/tags/v([0-9]+\.[0-9]+\.[0-9]+)$') { [Version]$Matches[1] } } |
            Where-Object { $_ -lt $current } | Sort-Object -Descending | Select-Object -First $Releases)
    }
    if (!$versions.Count) { throw 'No earlier release was found.' }
    foreach ($version in $versions) {
        $old = Get-VersionFiles "refs/tags/v$version" "v$version"
        $updated = Expand-Backend "s$version"
        Invoke-PatchStep $old $updated
        # The second round is the player's next setup.
        foreach ($round in 'Update', 'Second setup after the update') {
            try { Invoke-PatchStep $new $updated } catch { throw "$round from v${version}: $($_.Exception.Message)" }
            if (!(Test-SameSources $clean $updated)) { throw "$round from v$version gives other sources than a clean install." }
        }
        Write-Host "Update from v${version}: ok, the same sources as a clean install"
    }
    $global:LASTEXITCODE = 0
} finally {
    [IO.Directory]::Delete($work, $true)
}
