[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Disc,
    [ValidateSet('Inspect', 'Prepare', 'Play')][string]$Mode = 'Play',
    [string]$DataDirectory,
    [string]$SetupDirectory,
    [string]$BackendArchive,
    [string]$ToolsDirectory,
    [ValidateRange(1, 16)][int]$Jobs = 8,
    [ValidateRange(0, 100000)][int]$FrameLimit = 0,
    [ValidateSet('Standard','SDL')][string]$Presentation,
    [ValidateSet('1', '2', '3', '4', '6', '8', 'auto', 'low-spec', 'low-spec-single')][string]$RenderScale,
    [ValidateSet('off','2','4')][string]$RoadFilter,
    [ValidateSet('guest','base','blend')][string]$MipFilter,
    [ValidateSet('Auto','On','Off')][string]$VSync = 'Auto',
    [ValidateSet('classic', 'racing-triggers', 'wheel')][string]$ControllerLayout,
    [ValidatePattern('^[0-9]{3,4}x[0-9]{3,4}$')][string]$WindowSize,
    [long]$TestClock,
    [int[]]$CaptureFrame,
    [string[]]$Press,
    [switch]$Direct,
    [switch]$Fullscreen,
    [switch]$Widescreen,
    [switch]$WideCamera,
    [switch]$Headless,
    [switch]$MeasurePacing,
    [switch]$RecordGameAudio,
    [switch]$VirtualWheelTest,
    [switch]$NoSave
)

$ErrorActionPreference = 'Stop'
if ($RecordGameAudio -and !$MeasurePacing) { throw 'Use -RecordGameAudio with -MeasurePacing.' }
if ($MeasurePacing -and ($Headless -or !$FrameLimit -or $CaptureFrame -or $VirtualWheelTest -or $Mode -ne 'Play')) {
    throw 'Pacing requires windowed playback with a frame limit, no captures and no virtual wheel script.'
}
if ($WindowSize) {
    $WindowSize = $WindowSize.ToLowerInvariant()
    $width, $height = $WindowSize -split 'x'
    if ([int]$width -lt 320 -or [int]$width -gt 7680 -or [int]$height -lt 240 -or [int]$height -gt 4320) {
        throw 'Use a width of 320 to 7680 and a height of 240 to 4320.'
    }
}
if ($RenderScale -in @('low-spec', 'low-spec-single') -or ([Environment]::ProcessorCount -le 2 -and !$PSBoundParameters.ContainsKey('Jobs'))) {
    $Jobs = [Math]::Min(2, $Jobs)
}
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root 'local'
$setup = if ($SetupDirectory) { [IO.Path]::GetFullPath($SetupDirectory) } else { Join-Path $local 'setup' }
$backendRevision = '157e1781de61c1b338986a8f6350024838c048f1'
$runnerRevision = 'txrd-22'
$backend = Join-Path $setup "ps2-native-recomp-$backendRevision"
$toolchain = if ($ToolsDirectory) { (Resolve-Path -LiteralPath $ToolsDirectory).Path } else { Join-Path $setup 'portable' }
$archive = if ($BackendArchive) { (Resolve-Path -LiteralPath $BackendArchive).Path } else {
    Join-Path $setup "ps2-native-recomp-$backendRevision.zip"
}
$archiveHash = '4548F2B3354BB7CD10A42E93B1769AC4D21F69A1F22037F41A8B12A3C146DC4E'
$discPath = (Resolve-Path -LiteralPath $Disc).Path
if (![IO.File]::Exists($discPath) -or [IO.Path]::GetExtension($discPath) -ine '.iso') {
    throw 'Choose an extracted PS2 DVD ISO.'
}

$priorEnvironment = @{}
foreach ($entry in [Environment]::GetEnvironmentVariables('Process').GetEnumerator()) {
    $priorEnvironment[$entry.Key] = $entry.Value
}

[void][IO.Directory]::CreateDirectory($setup)
# A different title may still be preparing a shared toolchain on restart.
$lockPath = Join-Path $setup '.setup.lock'
$wait = [Diagnostics.Stopwatch]::StartNew()
$nextNotice = 0
while ($true) {
    try {
        $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
        break
    } catch [System.IO.IOException] {
        # Retry only Windows sharing and lock violations. Surface other I/O errors immediately.
        if (($_.Exception.HResult -band 0xffff) -notin 32, 33) { throw }
        if ($wait.Elapsed.TotalSeconds -ge 300) {
            throw "Setup is still busy after five minutes. Wait for the other setup to finish and retry. Lock file: $lockPath"
        }
        if ($wait.Elapsed.TotalSeconds -ge $nextNotice) {
            if ($Mode -eq 'Prepare') {
                Write-Output 'progress 0.01 Waiting for the other setup to finish'
            } else {
                Write-Host 'Waiting for the other setup to finish...'
            }
            $nextNotice += 20
        }
        Start-Sleep -Milliseconds 400
    }
}
$discHandle = $null
try {
    $discHandle = [IO.File]::OpenRead($discPath)
    if ($Mode -eq 'Prepare') { Write-Output 'progress 0.05 Preparing the local tools' }
    $env:TEMP = [IO.Directory]::CreateDirectory((Join-Path $setup 'temp')).FullName
    $env:TMP = $env:TEMP
    # Never publish a partial extraction. Older installers extracted directly into the cache.
    function Test-BackendFiles([string]$Folder) {
        foreach ($file in 'scripts/port.sh','scripts/portable.ps1','CMakeLists.txt','host/window.cpp','runtime/src/system.cpp') {
            if (![IO.File]::Exists((Join-Path $Folder $file))) { return $false }
        }
        return $true
    }
    function Install-VerifiedBackend([string]$Zip, [string]$Target) {
        $parent = [IO.Path]::GetDirectoryName($Target)
        $stage = Join-Path $parent ([IO.Path]::GetRandomFileName())
        [void][IO.Directory]::CreateDirectory($stage)
        try {
            $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
            $name = [IO.Path]::GetFileName($Target)
            $candidate = Join-Path $stage $name
            $complete = $false
            if ([IO.File]::Exists($tar)) {
                try {
                    & $tar -xmf $Zip -C $stage
                    $complete = $LASTEXITCODE -eq 0 -and (Test-BackendFiles $candidate)
                } catch {
                    Write-Warning $_.Exception.Message
                }
            }
            if (!$complete) {
                Write-Warning 'Retrying the verified backend ZIP with .NET.'
                Add-Type -AssemblyName System.IO.Compression.FileSystem
                $retry = Join-Path $stage 'zip'
                [IO.Compression.ZipFile]::ExtractToDirectory($Zip, $retry)
                $candidate = Join-Path $retry $name
                if (!(Test-BackendFiles $candidate)) { throw 'The extracted backend is incomplete.' }
            }
            if ([IO.Directory]::Exists($Target)) {
                $saved = Join-Path $parent ('incomplete-' + [IO.Path]::GetRandomFileName())
                [IO.Directory]::Move($Target, $saved)
                Write-Warning "Preserved the incomplete backend in $saved"
            }
            [IO.Directory]::Move($candidate, $Target)
        } finally {
            # Only this invocation's private staging directory is disposable.
            if ([IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName($stage) -eq $parent) {
                [IO.Directory]::Delete($stage, $true)
            }
        }
    }
    if (!(Test-BackendFiles $backend)) {
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest -Uri "https://codeload.github.com/exoteric33/ps2-native-recomp/zip/$backendRevision" -OutFile "$archive.partial" -TimeoutSec 120
            if ((Get-FileHash -LiteralPath "$archive.partial").Hash -ne $archiveHash) {
                throw 'The downloaded backend archive does not match the pinned snapshot.'
            }
            Move-Item -LiteralPath "$archive.partial" -Destination $archive
        }
        if ((Get-FileHash -LiteralPath $archive).Hash -ne $archiveHash) {
            throw 'The local backend archive does not match the pinned snapshot.'
        }
        Install-VerifiedBackend $archive $backend
    }
    # Windows PowerShell resolves executable paths as wildcard patterns.
    function Get-TxrCommandPath([string]$Path) {
        if ($PSVersionTable.PSVersion.Major -le 5) { return [Management.Automation.WildcardPattern]::Escape($Path) }
        return $Path
    }
    $environment = Join-Path $toolchain 'env.ps1'
    $probes = Join-Path $toolchain '.txr-tools-ready'
    if (!(Test-Path -LiteralPath $environment -PathType Leaf) -or
        (!$ToolsDirectory -and !$Direct -and !(Test-Path -LiteralPath $probes -PathType Leaf))) {
        if ($ToolsDirectory) { throw 'Expected an existing portable toolchain with env.ps1.' }
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        # Load the pinned installer in a child scope so failed probes throw before the build.
        & {
            . (Get-TxrCommandPath (Join-Path $backend 'scripts/portable.ps1')) -Dir $toolchain
            function Show-Version([string]$Label, [string]$Exe, [string[]]$Arguments) {
                $lines = @(& (Get-TxrCommandPath $Exe) @Arguments)
                if ($LASTEXITCODE -ne 0 -or !$lines.Count) { throw "$Label failed to start." }
                Write-Host "  $Label $($lines[0])"
            }
            try { Main }
            catch {
                # Main rechecks the verified archives and clears its own partial extraction.
                if ($_.Exception.Message -notlike 'tar.exe could not unpack *') { throw }
                Write-Warning 'Windows tar failed. Retrying portable setup with .NET ZIP extraction.'
                $NoTar = $true
                Main
            }
        }
        [IO.File]::WriteAllText($probes, $backendRevision)
    }
    $python = Join-Path $toolchain 'python/python.exe'
    $identityJson = & (Get-TxrCommandPath $python) -B -I (Join-Path $PSScriptRoot 'Inspect-Disc.py') $backend $discPath
    if ($LASTEXITCODE) { throw 'Disc inspection failed.' }
    if ($Mode -eq 'Inspect') {
        Write-Output $identityJson
        return
    }
    $identity = $identityJson | ConvertFrom-Json
    $game = $identity.runner_slot
    Write-Host "Tokyo Xtreme Racer Drift $($identity.serial) $($identity.version) ($($identity.video))"

    $env:MSYSTEM = 'MINGW64'
    $env:PS2_JOBS = [string]$Jobs
    & (Get-TxrCommandPath $environment) -Quiet -Keep 'MSYSTEM', 'PS2_JOBS', 'PS2_GS', 'PS2_GPU_BACKEND', 'PS2_EE_LIVE_BG', 'PS2_LANGUAGE',
        'PS2_SCALE', 'PS2_ROAD_AF', 'PS2_MIP_FILTER', 'PS2_PREWARM_ULTRA', 'PS2_INTERP_RANGE', 'PS2_TILE_THREAD', 'PS2_GPU_SUBMIT_THREAD', 'PS2_GPU_LOW_POWER', 'PS2_PAD_PROFILE',
        'PS2_WHEEL_FFB', 'PS2_WHEEL_FFB_INVERT', 'PS2_VU_LIVE_PRIORITY', 'PS2_VU_LIVE_JOBS',
        'PS2_GS_NATIVE32', 'PS2_GS_NATIVE_TRIANGLES', 'PS2_GS_DECODE_SPRITE', 'PS2_GS_TILE_BOUNDS'
    $env:GIT_CEILING_DIRECTORIES = $setup
    $git = Join-Path $toolchain 'mingit/cmd/git.exe'
    # The previous release already has the GPU part of the shared patch.
    # Repair just the old generator before checking the full patch in reverse.
    $migration = Join-Path $root 'patches/vu1-migration.diff'
    try {
        $ErrorActionPreference = 'Continue'
        & $git -C $backend apply --check --no-index $migration 2>$null
        $needsMigration = $LASTEXITCODE -eq 0
    } finally {
        $ErrorActionPreference = 'Stop'
    }
    if ($needsMigration) {
        & $git -C $backend apply --no-index $migration
        if ($LASTEXITCODE) { throw 'Could not update the cached VU1 compiler.' }
    }
    $patches = @('ps2-native-recomp-v0.0.5-windows-setup.patch',
        'ps2-native-recomp-txr-compiler-path.patch',
        'ps2-native-recomp-vu1-setup-drain.patch',
        'ps2-native-recomp-txr-display.patch',
        'ps2-native-recomp-txr-window-drain.patch', 'ps2-native-recomp-pad-pressure.patch',
        'ps2-native-recomp-racing-triggers.patch', 'ps2-native-recomp-wheel.patch',
        'ps2-native-recomp-wheel2-feedback.patch', 'ps2-native-recomp-pad-menu-test.patch',
        'ps2-native-recomp-pad-shoulders.patch',
        'ps2-native-recomp-virtual-trigger-range.patch', 'ps2-native-recomp-z-audio-stall.patch',
        'ps2-native-recomp-z-audio-start.patch',
        'ps2-native-recomp-z-audio-tempo.patch',
        'ps2-native-recomp-z-audio-video-start.patch',
        'ps2-native-recomp-z-frame-timer.patch',
        'ps2-native-recomp-z-queue-memory.patch',
        'ps2-native-recomp-z-render-extent.patch',
        'ps2-native-recomp-z-capture-rgb.patch',
        'ps2-native-recomp-z-card-write.patch', 'ps2-native-recomp-z-picture-filters.patch',
        'ps2-native-recomp-z-sound-headroom.patch',
        'ps2-native-recomp-z-log-exit.patch',
        'ps2-native-recomp-z-queue-start.patch',
        'ps2-native-recomp-z-startup-draw.patch',
        'ps2-native-recomp-z-startup-arena.patch',
        'ps2-native-recomp-z-readback-limit.patch',
        'ps2-native-recomp-z-exact-gs-reads.patch',
        'ps2-native-recomp-z-batch-base-sprites.patch',
        'ps2-native-recomp-v0.0.5-gs-upload-cache-overlap.patch',
        'ps2-native-recomp-racing-key-card.patch',
        'ps2-native-recomp-z-quick-menu-audio.patch',
        'ps2-native-recomp-z-auto-scale.patch',
        'ps2-native-recomp-z-sdl-auto-scale.patch',
        'ps2-native-recomp-z-sustained-load.patch',
        'ps2-native-recomp-z-sample-spans.patch',
        'ps2-native-recomp-z-vram-scale.patch',
        'ps2-native-recomp-z-wide-camera.patch',
        'ps2-native-recomp-z-window-cadence.patch',
        'ps2-native-recomp-z-zz-display-queue.patch',
        'ps2-native-recomp-z-zzz-vector-and-fields.patch',
        'ps2-native-recomp-z-zzzz-gamepad-buttons.patch',
        'ps2-native-recomp-z-zzzzzz-achievements.patch',
        'ps2-native-recomp-z-zzzzzzz-mipmap-warmup.patch',
        'ps2-native-recomp-z-zzzzzzzzzzz-axis.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzz-fifo-copy.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzz-stereo-bus.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzz-vu0-returns.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzz-scale-cache.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzz-audio-drain.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzz-present-times.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzz-sdl-timing.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzz-sdl-submit.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzzz-hud-samples.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzzzz-vif-linear.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzzzzz-bus-state.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzzzzzzz-reduce-aa.patch',
        'ps2-native-recomp-z-zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-audio-pace.patch')

    # Later patches edit lines added by earlier ones. Check the stack in reverse
    # on private copies, leaving the installed sources intact even on failure.
    function Get-InstalledPatchCount {
        $paths = @($patches | ForEach-Object { Join-Path $root "patches/$_" })
        $files = @{}
        foreach ($path in $paths) {
            foreach ($line in [IO.File]::ReadLines($path)) {
                if ($line -match '^(?:\+\+\+ b|--- a)/([^\t]+)') {
                    $relative = $Matches[1]
                    if ($relative -match '(^|/)\.\.(/|$)|[:\\]|^/') { throw 'Invalid patch path.' }
                    $files[$relative] = $true
                }
            }
        }
        $stage = Join-Path $env:TEMP ([IO.Path]::GetRandomFileName())
        [void][IO.Directory]::CreateDirectory($stage)
        try {
            foreach ($relative in $files.Keys) {
                $source = Join-Path $backend $relative
                if (![IO.File]::Exists($source)) { continue }
                $target = Join-Path $stage $relative
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
                [IO.File]::Copy($source, $target)
            }
            $ErrorActionPreference = 'Continue'
            for ($n = $paths.Count; $n -gt 0; $n--) {
                & $git -C $stage apply --reverse --check --no-index $paths[$n-1] 2>$null
                if ($LASTEXITCODE) { continue }
                $reverse = $paths[($n-1)..0]
                & $git -C $stage apply --reverse --no-index --whitespace=nowarn @reverse 2>$null
                if (!$LASTEXITCODE) { return $n }
                break
            }
            return 0
        } finally {
            [IO.Directory]::Delete($stage, $true)
        }
    }
    $installed = 0
    if (!$Direct -and [IO.File]::Exists((Join-Path $backend 'host/wheel_force.hpp'))) {
        $installed = Get-InstalledPatchCount
    }
    foreach ($patchName in $patches) {
        if ($installed -gt 0) { $installed--; continue }
        if ($Direct) { break }
        $patch = Join-Path $root "patches/$patchName"
        try {
            $ErrorActionPreference = 'Continue'
            & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index $patch 2>$null
            $applied = $LASTEXITCODE -eq 0
            # The compact display path extends three older GPU hunks. Check
            # the full successor and any remaining files before skipping them.
            if (!$applied -and $patchName -in @('ps2-native-recomp-z-render-extent.patch',
                    'ps2-native-recomp-z-readback-limit.patch', 'ps2-native-recomp-z-zz-display-queue.patch')) {
                $fieldsPatch = Join-Path $root 'patches/ps2-native-recomp-z-zzz-vector-and-fields.patch'
                & $git -C $backend apply --check --reverse --no-index $fieldsPatch 2>$null
                $applied = $LASTEXITCODE -eq 0
                if ($applied -and $patchName -eq 'ps2-native-recomp-z-render-extent.patch') {
                    & $git -C $backend apply --check --reverse --no-index '--exclude=runtime/src/gs/gpu/gpu.cpp' $patch 2>$null
                    $applied = $LASTEXITCODE -eq 0
                }
            }
            # The SDL change replaces one condition in the original window hook.
            # The wide camera extends the display diagnostics and the SDL window hook.
            if (!$applied -and $patchName -eq 'ps2-native-recomp-txr-display.patch') {
                $widePatch = Join-Path $root 'patches/ps2-native-recomp-z-wide-camera.patch'
                & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index $widePatch 2>$null
                $applied = $LASTEXITCODE -eq 0
            }
            if (!$applied -and $patchName -eq 'ps2-native-recomp-z-auto-scale.patch') {
                $presentPatch = Join-Path $root 'patches/ps2-native-recomp-z-sdl-auto-scale.patch'
                & $git -C $backend apply --check --reverse --no-index $presentPatch 2>$null
                if ($LASTEXITCODE -eq 0) {
                    & $git -C $backend apply --check --reverse --no-index '--exclude=host/window.cpp' $patch 2>$null
                    $applied = $LASTEXITCODE -eq 0
                }
            }
            # The tempo patch extends the stall guard on a reused backend.
            if (!$applied -and $patchName -eq 'ps2-native-recomp-z-audio-stall.patch') {
                $tempoPatch = Join-Path $root 'patches/ps2-native-recomp-z-audio-tempo.patch'
                & $git -C $backend apply --check --reverse --no-index $tempoPatch 2>$null
                $applied = $LASTEXITCODE -eq 0
            }
            # Gamepad swaps change the final mask in the shoulder shortcut hook.
            if (!$applied -and $patchName -eq 'ps2-native-recomp-pad-shoulders.patch') {
                $buttonsPatch = Join-Path $root 'patches/ps2-native-recomp-z-zzzz-gamepad-buttons.patch'
                & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index $buttonsPatch 2>$null
                if ($LASTEXITCODE -eq 0) {
                    & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index '--exclude=host/window.cpp' $patch 2>$null
                    $applied = $LASTEXITCODE -eq 0
                }
            }
            # The USB extension changes the window hooks made by both pad patches.
            if (!$applied -and $patchName -in @('ps2-native-recomp-racing-triggers.patch', 'ps2-native-recomp-wheel.patch')) {
                $feedbackPatch = Join-Path $root 'patches/ps2-native-recomp-wheel2-feedback.patch'
                & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index $feedbackPatch 2>$null
                $applied = $LASTEXITCODE -eq 0
            }
            # Wheel support extends the trigger mapping in poll_port.
            if (!$applied -and $patchName -eq 'ps2-native-recomp-racing-triggers.patch') {
                $wheelPatch = Join-Path $root 'patches/ps2-native-recomp-wheel.patch'
                & (Get-TxrCommandPath $git) -C $backend apply --check --reverse --no-index $wheelPatch 2>$null
                $applied = $LASTEXITCODE -eq 0
            }
        } finally {
            $ErrorActionPreference = 'Stop'
        }
        if (!$applied) {
            & (Get-TxrCommandPath $git) -C $backend apply --no-index $patch
            if ($LASTEXITCODE) { throw "Could not apply $patchName to the pinned backend." }
        }
    }

    $runnerDirectory = Join-Path $backend "build/native-$game"
    $runner = Join-Path $runnerDirectory 'ps2run.exe'
    $ready = Join-Path $runnerDirectory '.txrd-ready'
    $discUnix = $discPath.Replace('\', '/')
    if (!(Test-Path -LiteralPath $ready -PathType Leaf) -or [IO.File]::ReadAllText($ready) -ne $runnerRevision -or
        !(Test-Path -LiteralPath $runner -PathType Leaf) -or
        !(Test-Path -LiteralPath (Join-Path $runnerDirectory 'SDL2.dll') -PathType Leaf)) {
        if ($Direct) { throw 'Run Prepare before launching this disc.' }
        # The setup lock is released for gameplay. A previous version may still be running.
        if (Test-Path -LiteralPath $runner -PathType Leaf) {
            $active = Get-Process -Name ps2run -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -eq $runner } | Select-Object -First 1
            if ($active) {
                throw "Close this game's running window (PID $($active.Id)) and retry setup to update it."
            }
        }
        # A failed linker must never leave the old readiness marker on a partial build.
        if (Test-Path -LiteralPath $ready -PathType Leaf) { [IO.File]::Delete($ready) }
        # CMake globs its own compiler modules. A literal bracket in the toolchain
        # path can leave the generated compiler identification source empty.
        $buildRoot = $backend
        $buildTools = $toolchain
        if (($backend + $toolchain) -match '[\[\]]') {
            $fso = New-Object -ComObject Scripting.FileSystemObject
            $buildRoot = $fso.GetFolder($backend).ShortPath
            $buildTools = $fso.GetFolder($toolchain).ShortPath
            if (($buildRoot + $buildTools) -match '[\[\]]') {
                throw 'Short names are disabled. Pick a setup directory without square brackets.'
            }
            $env:Path = $env:Path.Replace($toolchain, $buildTools)
        }
        Push-Location -LiteralPath $buildRoot
        try {
            # Some launchers keep only the last lines of setup output.
            $buildTail = New-Object 'System.Collections.Generic.Queue[string]'
            $firstError = $null
            $buildExit = $null
            try {
                # Windows PowerShell tags native stderr as non-terminating errors.
                $ErrorActionPreference = 'Continue'
                $global:LASTEXITCODE = $null
                & (Get-TxrCommandPath (Join-Path $buildTools 'mingit/usr/bin/bash.exe')) scripts/port.sh $game $discUnix --native-only --no-explore 2>&1 | ForEach-Object {
                    $line = $_.ToString()
                    Write-Host $line
                    $line = $line.Substring(0, [Math]::Min(2048, $line.Length))
                    if (!$firstError -and $line -match '(?i)error:|cmake error|^failed:|permission denied|no such file') {
                        $firstError = $line
                    }
                    if ($buildTail.Count -eq 100) { [void]$buildTail.Dequeue() }
                    $buildTail.Enqueue($line)
                }
                $buildExit = $LASTEXITCODE
            } finally { $ErrorActionPreference = 'Stop' }
            if ($buildExit -ne 0 -or !(Test-Path -LiteralPath $runner -PathType Leaf)) {
                if ($DataDirectory) {
                    try {
                        $logs = [IO.Directory]::CreateDirectory((Join-Path $DataDirectory 'logs')).FullName
                        $details = @("Build exit code $buildExit", $firstError) + $buildTail.ToArray()
                        [IO.File]::WriteAllLines((Join-Path $logs 'last-build-error.txt'), [string[]]$details)
                        Write-Host 'Build details saved to logs/last-build-error.txt. Remove personal paths before sharing.'
                    } catch { Write-Warning 'Could not save the build log.' }
                }
                throw 'Native runner build failed.'
            }
            [IO.File]::WriteAllText($ready, $runnerRevision)
        } finally {
            Pop-Location
        }
    }
    if (!$DataDirectory) { $DataDirectory = Join-Path $local 'player' }
    $player = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($DataDirectory)).FullName
    $runtime = Join-Path $player "cache/$backendRevision/$game"
    $compiler = Join-Path $toolchain 'llvm-mingw/bin/clang++.exe'
    & (Join-Path $toolchain 'python/python.exe') -B -I (Join-Path $PSScriptRoot 'Run-PreparedWindows.py') --stage-runtime $compiler $runner
    if ($LASTEXITCODE) { throw 'Could not stage the Windows runner dependencies. Run setup again.' }
    if (!$Direct) {
        $warmOptions = @('--disc', $discPath, '--runner', $runner, '--compiler', $compiler,
            '--cache', $runtime, '--serial', $identity.serial, '--version', $identity.version)
        if ($Mode -eq 'Prepare') { $warmOptions += '--progress' }
        & (Get-TxrCommandPath $python) -B -I (Join-Path $PSScriptRoot 'Warm-Stage.py') @warmOptions
        if ($LASTEXITCODE) { Write-Warning 'TXRD warm-up did not finish. Live compilation remains available.' }
    }
    if ($Mode -eq 'Prepare') {
        Write-Output 'progress 1.0 Ready to play'
        Write-Output $runner
        return
    }

    $lock.Dispose()
    $lock = $null
    $logs = [IO.Directory]::CreateDirectory((Join-Path $player 'logs')).FullName
    # Carry a successful graphics recovery into play, unless the user chose an API.
    if (!$env:PS2_GPU_BACKEND -and (Test-Path -LiteralPath (Join-Path $runtime '.prefer-vulkan') -PathType Leaf)) {
        $env:PS2_GPU_BACKEND = 'vulkan'
        Write-Host 'Using Vulkan after successful setup recovery.'
    }
    $env:PS2_EE_LIVE = Join-Path $runtime 'ee'
    $env:PS2_VU_LIVE = Join-Path $runtime 'vu'
    $env:PS2_VU_CXX = $compiler
    # Keep interactive play at the backend default. Bound unattended capture workers.
    if ($Headless) {
        if (!$env:PS2_VU_LIVE_PRIORITY) { $env:PS2_VU_LIVE_PRIORITY = 'normal' }
        if (!$env:PS2_VU_LIVE_JOBS) { $env:PS2_VU_LIVE_JOBS = '2' }
        # Set after portable environment cleanup. Short captures must finish queued compiler jobs.
        if ($CaptureFrame) { $env:PS2_VU_LIVE_DRAIN = '1' }
    }
    $env:PS2_EE_CXX = $compiler
    $env:PS2_EE_LIVE_REPEATED_INTERPRET = '1'
    if (!$env:PS2_LANGUAGE) { $env:PS2_LANGUAGE = '1' }
    if (!$Headless -and $Presentation -eq 'SDL') {
        $env:PS2_SDL_RENDERER = '1'
        if ($VSync -ne 'Auto') {
            $env:SDL_RENDER_VSYNC = if ($VSync -eq 'On') { '1' } else { '0' }
        }
    } elseif ($Presentation -eq 'Standard') {
        $env:PS2_SDL_RENDERER = $null
    }
    if ($RenderScale -in @('low-spec', 'low-spec-single')) {
        if ($RenderScale -eq 'low-spec-single' -and !$Headless) { $env:PS2_ONE_THREAD = '1' }
        $RenderScale = '1'
        $env:PS2_HW_CHECK_THREADS = '0'
        $env:PS2_NO_VU_THREAD = '1'
        $env:PS2_VU_LIVE_JOBS = '1'
        $env:PS2_EE_LIVE_JOBS = '1'
        if (!$WindowSize -and !$Fullscreen -and !$Headless) { $WindowSize = '640x480' }
    }
    if ($RoadFilter) { $env:PS2_ROAD_AF = if ($RoadFilter -eq 'off') { '0' } else { $RoadFilter } }
    if ($MipFilter) { $env:PS2_MIP_FILTER = $MipFilter }
    if ($RenderScale) {
        $env:PS2_AUTO_SCALE = if ($RenderScale -eq 'auto') { '1' } else { '0' }
        $env:PS2_SCALE = if ($RenderScale -eq 'auto') { '2' } else { $RenderScale }
    }
    # Presentation and guest speed are independent. Never disable audio pacing here.
    if (!$Headless -and $VSync -ne 'Auto') {
        $env:PS2_PRESENT_MODE = if ($VSync -eq 'On') { 'fifo' } else { 'immediate' }
        Write-Host "Requested VSync $VSync. Check the runner log for the active presentation mode."
    }
    if ($ControllerLayout) { $env:PS2_PAD_PROFILE = $ControllerLayout }
    if (!$Headless -and $RenderScale -in @('3', '4', '6', '8')) {
        if ($null -eq $env:PS2_TILE_THREAD) { $env:PS2_TILE_THREAD = '1' }
        if ($null -eq $env:PS2_GPU_SUBMIT_THREAD) { $env:PS2_GPU_SUBMIT_THREAD = '1' }
    }
    if ($WindowSize) { $env:PS2_WINDOW_SIZE = $WindowSize }
    if ($WideCamera) { $env:PS2_WIDE_CAMERA = "1" }
    $runnerArgs = @('--disc', $discUnix, '--game-dir', $player, '--no-record')
    if (!$Headless) { $runnerArgs += '--window' }
    if ($Fullscreen) {
        if ($null -eq $env:SDL_WINDOWS_DPI_AWARENESS) { $env:SDL_WINDOWS_DPI_AWARENESS = 'permonitorv2' }
        $runnerArgs += '--fullscreen'
    }
    if ($Widescreen -or $WideCamera) { $runnerArgs += '--widescreen' }
    $runnerArgs += if ($identity.video -eq 'PAL') { '--pal' } else { '--ntsc' }
    if (!$NoSave) { $runnerArgs += '--memcard', (Join-Path $player ("txrd-" + $identity.serial.ToLowerInvariant() + '.ps2')) }
    if ($FrameLimit) { $runnerArgs += '--frames', $FrameLimit.ToString() }
    if ($TestClock) { $runnerArgs += '--rtc', $TestClock.ToString() }
    if ($CaptureFrame) {
        $frames = [IO.Directory]::CreateDirectory((Join-Path $player 'frames')).FullName
        $runnerArgs += '--frames-dir', $frames, '--frame-every', '0'
        foreach ($frame in $CaptureFrame) { $runnerArgs += '--frame-at', $frame.ToString() }
    }
    foreach ($inputPress in $Press) { $runnerArgs += '--press', $inputPress }
    $started = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $log = Join-Path $logs "runner-$started.stderr.log"
    $argLine = $runnerArgs | ForEach-Object { '"' + ($_ -replace '(\\+)$', '$1$1') + '"' }
    Write-Host "Runner log: $log"
    # Start-Process interprets bracketed player and log paths as wildcards on Windows PowerShell.
    # Drain both pipes concurrently and keep the original UTF-8 bytes for diagnostics.
    $process = [Diagnostics.Process]::new()
    $stderr = $stdout = $null
    try {
        $info = $process.StartInfo
        $info.FileName = $runner
        $info.Arguments = $argLine -join ' '
        $info.WorkingDirectory = $player
        $info.UseShellExecute = $false
        if ($MeasurePacing) {
            # Apply only to play, after setup has finished. Keep the limiter and audio device active.
            $info.EnvironmentVariables['PS2_FRAME_LOG'] = (Join-Path $logs "runner-$started.frames.csv")
            $info.EnvironmentVariables['PS2_HITCH_LOG'] = '100'
            $info.EnvironmentVariables['PS2_NO_BEEP'] = '1'
            $info.EnvironmentVariables['PS2_WHEEL_FFB'] = 'off'
            if ($RecordGameAudio) {
                $info.EnvironmentVariables['PS2_AUDIO_HEARD'] = (Join-Path $logs "runner-$started.heard.wav")
            }
        }
        if ($VirtualWheelTest) {
            if ($Headless -or !$FrameLimit -or !$CaptureFrame -or $ControllerLayout -ne 'wheel' -or
                !(Test-Path -LiteralPath "$player/virtual-wheel.txt" -PathType Leaf)) {
                throw 'Use Test-Route.ps1 -VirtualWheel with a fresh capture profile.'
            }
            # Only the test process gets scripted inputs. Never enable motor output in this mode.
            $info.EnvironmentVariables['PS2_WHEEL_FFB'] = 'trace'
            $info.EnvironmentVariables['PS2_KEYS'] = "$player/keys.ini"
            $info.EnvironmentVariables['PS2_PAD_SCRIPT'] = "$player/virtual-wheel.txt"
            $info.EnvironmentVariables['PS2_PAD_LOG'] = '1'
            $info.EnvironmentVariables['PS2_NO_BEEP'] = '1'
            $info.EnvironmentVariables['PS2_NO_LIMIT'] = '1'
            $info.EnvironmentVariables['PS2_VU_LIVE_PRIORITY'] = 'normal'
            $info.EnvironmentVariables['PS2_VU_LIVE_JOBS'] = '2'
            $info.EnvironmentVariables['PS2_VU_LIVE_DRAIN'] = '1'
        }
        $info.CreateNoWindow = $true
        $info.RedirectStandardError = $true
        $info.RedirectStandardOutput = $true
        $stderr = [IO.File]::Open($log, 'CreateNew', 'Write', 'ReadWrite')
        $stdout = [IO.File]::Open((Join-Path $logs "runner-$started.stdout.log"), 'CreateNew', 'Write', 'ReadWrite')
        [void]$process.Start()
        $errors = $process.StandardError.BaseStream.CopyToAsync($stderr)
        $output = $process.StandardOutput.BaseStream.CopyToAsync($stdout)
        $process.WaitForExit()
        [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($errors, $output))
        $code = $process.ExitCode
    } finally {
        if ($stderr) { $stderr.Dispose() }
        if ($stdout) { $stdout.Dispose() }
        $process.Dispose()
    }
    if ($code) {
        Get-Content -LiteralPath $log -Tail 30 | Write-Host
        throw "The runner stopped with exit code $code."
    }
} finally {
    if ($discHandle) { $discHandle.Dispose() }
    if ($lock) { $lock.Dispose() }
    foreach ($key in [Environment]::GetEnvironmentVariables('Process').Keys) {
        if (!$priorEnvironment.ContainsKey($key)) { [Environment]::SetEnvironmentVariable($key, $null, 'Process') }
    }
    foreach ($key in $priorEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($key, $priorEnvironment[$key], 'Process')
    }
}
