# A virus scanner can hold the files of a folder for a moment. Windows does not move the folder then.
function Move-ToolFolder([string]$From, [string]$To) {
    for ($try = 1; ; $try++) {
        try { [IO.Directory]::Move($From, $To); return }
        catch [IO.IOException] { if ($try -ge 20) { throw } }
        catch [UnauthorizedAccessException] { if ($try -ge 20) { throw } }
        Start-Sleep -Milliseconds 500
    }
}

# CMake looks for its list of compilers with a search pattern below its own folder. Square brackets have a meaning there, so in a folder such as
# "Games [PS2]" it would know no compiler. The edit is the one of TOCA Race Driver 2 Recomp, and ToolIntegrity.cs accepts exactly this.
function Repair-CompilerSearch([string]$CMake) {
    if ($CMake -notmatch '[[\]]') { return }
    foreach ($share in [IO.Directory]::GetDirectories((Join-Path $CMake 'share'), 'cmake-*')) {
        $module = Join-Path $share 'Modules/CMakeCompilerIdDetection.cmake'
        $text = [IO.File]::ReadAllText($module)
        $search = '${CMAKE_ROOT}/Modules/Compiler/*-'
        if (!$text.Contains($search)) { continue }
        $begin = 'function(compiler_id_detection outvar lang)'
        if (!$text.Contains($begin)) { throw 'The compiler search of CMake is not the expected one.' }
        $escape = '  string(REGEX REPLACE "([][])" "[\\1]" compiler_module_root "${CMAKE_ROOT}")'
        [IO.File]::WriteAllText("$module.new", $text.Replace($begin, "$begin`n$escape").Replace($search, '${compiler_module_root}/Modules/Compiler/*-'))
        [IO.File]::Replace("$module.new", $module, [NullString]::Value)
    }
}

# Called under the game's setup lock. Never execute the cached installer or
# environment script on the strength of a ready marker alone.
function Initialize-VerifiedTools {
    param([string]$RootPath, [string]$Installer, [string]$LauncherAssembly,
          [switch]$ReadOnly, [switch]$AutoModellista, [switch]$Progress)

    if (-not ('ToolIntegrity' -as [type])) {
        if ($LauncherAssembly) {
            # As bytes: .NET refuses to load a file by its path when Windows marked it as downloaded from the internet.
            [void][Reflection.Assembly]::Load([IO.File]::ReadAllBytes([IO.Path]::GetFullPath($LauncherAssembly)))
        } else {
            Add-Type -LiteralPath (Join-Path $PSScriptRoot 'ToolIntegrity.cs')
        }
    }
    $RootPath = [IO.Path]::GetFullPath($RootPath)
    [ToolIntegrity]::CheckRoot($RootPath)
    $bootstrap = if ($AutoModellista) { '20feaa08a9ea36d27435024649c14c6f783a72bdbbaf8f526b07116e7cd022ed' }
                 else { 'e7c27f50767b82e80936dd106b282300f69984a8338ca4ad6b69cd7ecafd8100' }
    if (![ToolIntegrity]::TextMatches($Installer, $bootstrap)) {
        throw 'Portable installer integrity check failed. Restore the original launcher support files.'
    }
    $scriptPath = $Installer
    if ($PSVersionTable.PSVersion.Major -le 5) { $scriptPath = [Management.Automation.WildcardPattern]::Escape($Installer) }
    . $scriptPath -Dir $RootPath
    # With this switch the installer reports the bytes of a download twice a second. Every five seconds is enough to
    # show that a slow download still moves.
    $ForApp = $true
    $sinceLine = [Diagnostics.Stopwatch]::StartNew()
    $progressTitle = ''
    function Say([string]$text) {
        if ($text -match '^@app download (\d+) (\d+)$') {
            if ($sinceLine.ElapsedMilliseconds -lt 5000 -or [double]$Matches[2] -lt 5MB) { return }
            $text = '  {0:0} of {1:0} MB' -f ([double]$Matches[1] / 1MB), ([double]$Matches[2] / 1MB)
            $sinceLine.Reset()
            $sinceLine.Start()
        } elseif ($text -match '^  \S+ of \S+ MB \(\d+%\)$') { return }
        if ($progressTitle -and $text -match '^  (\d+ of \d+ MB|unpacking|checking)') { $text = "$progressTitle, $($text.Trim())" }
        Write-Host $text
    }
    $environmentPath = Join-Path $RootPath 'env.ps1'
    $environmentHash = '85227866814312eef494664396e8829f18ecaedc6ff7db11e53a87c74a967dfc'
    $environmentOK = $AutoModellista -or [ToolIntegrity]::TextMatches($environmentPath, $environmentHash)
    $pending = @($tools | Where-Object { ![ToolIntegrity]::Matches((Join-Path $RootPath $_.Name), $_.Name) })
    if (!$pending.Count -and $environmentOK) { return }
    if ($ReadOnly) {
        throw 'Missing or damaged portable tools. Run --prepare for managed tools or restore the custom toolchain.'
    }

    [ToolIntegrity]::CheckRoot($archives)
    [void][IO.Directory]::CreateDirectory($archives)
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072
    # Install-Tool only sees a fresh private destination. Retain the original
    # downloads folder and the upstream SHA-256 checks and retry logic.
    $Dir = Join-Path $RootPath ('.verify-' + [Guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($Dir)
    $scratch = Join-Path $Dir '.unpack'
    try {
        if ($pending.Count -eq $tools.Count) {
            Write-Host 'The first setup downloads about 280 MB of tools and builds the game for this PC.'
            Write-Host 'That usually takes 10 to 30 minutes, longer on a slow PC or connection, and happens only once.'
        }
        $step = 0
        foreach ($tool in $pending) {
            $step++
            if ($Progress) {
                $at = (0.05 + 0.1 * ($step - 1) / $pending.Count).ToString('0.00', [Globalization.CultureInfo]::InvariantCulture)
                $progressTitle = "progress $at Build tool $step of $($pending.Count): $($tool.Name)"
                Write-Host $progressTitle
            }
            Write-Host "Restoring $($tool.Name) from its verified archive"
            try { Install-Tool $tool }
            catch {
                if ($_.Exception.Message -notlike 'tar.exe could not unpack *') { throw }
                $NoTar = $true
                Install-Tool $tool
            }
            $new = Join-Path $Dir $tool.Name
            Say '  checking the files'
            if (![ToolIntegrity]::Matches($new, $tool.Name)) { throw "Invalid extracted $($tool.Name) files." }
            $old = Join-Path $RootPath $tool.Name
            $backup = $null
            if ([IO.Directory]::Exists($old)) {
                $backup = "$old.invalid-$([Guid]::NewGuid().ToString('N'))"
                Move-ToolFolder $old $backup
                Write-Host "Preserved previous folder at $backup"
            }
            try { Move-ToolFolder $new $old }
            catch {
                if ($backup) { Move-ToolFolder $backup $old }
                throw
            }
        }
        if (!$environmentOK) {
            Write-EnvFiles
            $fresh = Join-Path $Dir 'env.ps1'
            if (![ToolIntegrity]::TextMatches($fresh, $environmentHash)) { throw 'Unexpected environment script.' }
            if ([IO.File]::Exists($environmentPath)) {
                [IO.File]::Replace($fresh, $environmentPath, "$environmentPath.invalid-$([Guid]::NewGuid().ToString('N'))")
            } else { [IO.File]::Move($fresh, $environmentPath) }
        }
    } finally {
        if ([IO.Directory]::Exists($Dir)) { [IO.Directory]::Delete($Dir, $true) }
    }
}
