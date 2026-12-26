# Runs the patch step of Run-Windows.ps1 itself, without a disc or build tools: a clean install, then an update from each of the last releases.
# Windows keeps the patched sources of the version before. A released patch that changes makes every update stop with "Could not apply".
[CmdletBinding()]
param([Parameter(Mandatory)][string]$BackendArchive, [ValidateRange(1, 50)][int]$Releases = 5)

$ErrorActionPreference = 'Stop'
$repository = Split-Path -Parent $PSScriptRoot
$git = (Get-Command git.exe -CommandType Application | Select-Object -First 1).Source
$work = Join-Path ([IO.Path]::GetTempPath()) ('update-' + [Guid]::NewGuid().ToString('N'))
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
    $clean = Expand-Backend 'clean'
    Invoke-PatchStep $repository $clean
    Write-Host 'Clean install: ok'

    $source = Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*Recomp.cs' | Select-Object -First 1
    if ([IO.File]::ReadAllText($source.FullName) -notmatch 'const string Version = "([0-9.]+)"') { throw 'The launcher version is missing.' }
    $current = [Version]$Matches[1]
    $tags = @(& $git -C $repository ls-remote --tags --refs origin 'v*' | ForEach-Object { if ($_ -match 'refs/tags/v([0-9]+\.[0-9]+\.[0-9]+)$') { [Version]$Matches[1] } } |
        Where-Object { $_ -lt $current } | Sort-Object -Descending | Select-Object -First $Releases)
    if (!$tags.Count) { throw 'No earlier release was found.' }
    foreach ($version in $tags) {
        & $git -C $repository fetch --quiet --depth 1 origin "refs/tags/v${version}:refs/tags/v$version"
        if ($LASTEXITCODE) { throw "Could not fetch v$version." }
        $old = Join-Path $work "v$version"
        & $git -C $repository archive --format=zip "--output=$old.zip" "v$version" patches scripts
        if ($LASTEXITCODE) { throw "Could not read v$version." }
        Expand-Archive -LiteralPath "$old.zip" -DestinationPath $old
        $updated = Expand-Backend "sources-$version"
        Invoke-PatchStep $old $updated
        try { Invoke-PatchStep $repository $updated } catch { throw "Update from v${version}: $($_.Exception.Message)" }
        & $git diff --no-index --quiet $clean $updated
        if ($LASTEXITCODE) { throw "Update from v$version gives other sources than a clean install." }
        Write-Host "Update from v${version}: ok, the same sources as a clean install"
    }
} finally {
    [IO.Directory]::Delete($work, $true)
}
