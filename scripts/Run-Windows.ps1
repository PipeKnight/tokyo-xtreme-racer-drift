[CmdletBinding()]
param(
    [string]$LauncherAssembly,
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
$backendRevision = '4814ac0986bfa44f2387a50639f03c59c9d61b11'
$runnerRevision = 'txrd-29'
$backend = Join-Path $setup "ps2-native-recomp-$backendRevision-36200a82dffa"
$toolchain = if ($ToolsDirectory) { (Resolve-Path -LiteralPath $ToolsDirectory).Path } else { Join-Path $setup 'portable' }
$archive = if ($BackendArchive) { (Resolve-Path -LiteralPath $BackendArchive).Path } else {
    Join-Path $setup "ps2-native-recomp-$backendRevision-36200a82dffa.zip"
}
$archiveHash = '36200A82DFFAEA3D19214FB2D4348BB3CCB72E6472AB4D544CC7CDC94B528A51'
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
        foreach ($file in 'PIPEKNIGHT','scripts/port.sh','scripts/portable.ps1','CMakeLists.txt','host/window.cpp','runtime/src/system.cpp') {
            if (![IO.File]::Exists((Join-Path $Folder $file))) { return $false }
        }
        $marker = [IO.File]::ReadAllLines((Join-Path $Folder 'PIPEKNIGHT'))
        return $marker.Length -eq 2 -and $marker[0] -ceq 'tokyo-xtreme-racer-drift' -and $marker[1] -ceq $backendRevision
    }
    function Install-VerifiedBackend([string]$Zip, [string]$Target) {
        $parent = [IO.Path]::GetDirectoryName($Target)
        $stage = Join-Path $parent ([IO.Path]::GetRandomFileName())
        [void][IO.Directory]::CreateDirectory($stage)
        try {
            $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
            $name = "ps2-native-recomp-$backendRevision"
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
            # A virus scanner can hold new files briefly.
            for ($attempt = 1; ; $attempt++) {
                try { [IO.Directory]::Move($candidate, $Target); break }
                catch [IO.IOException] { if ($attempt -ge 10) { throw } }
                catch [UnauthorizedAccessException] { if ($attempt -ge 10) { throw } }
                Start-Sleep -Milliseconds 500
            }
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
            & py -3 (Join-Path $PSScriptRoot 'ps2nr_sdk.py') "$archive.partial" | Out-Host
            if ($LASTEXITCODE) { throw 'ps2nr SDK export failed.' }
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
    $helperPath = Join-Path $PSScriptRoot 'VerifiedTools.ps1'
    if ($PSVersionTable.PSVersion.Major -le 5) { $helperPath = [Management.Automation.WildcardPattern]::Escape($helperPath) }
    . $helperPath
    $environment = Join-Path $toolchain 'env.ps1'
    Initialize-VerifiedTools $toolchain (Join-Path $backend 'scripts/portable.ps1') $LauncherAssembly -ReadOnly:($Direct -or [bool]$ToolsDirectory)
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
    & (Get-TxrCommandPath $environment) -Quiet -Keep 'MSYSTEM', 'PS2_START_HINT', 'PS2_JOBS', 'PS2_GS', 'PS2_GPU_BACKEND', 'PS2_EE_LIVE_BG', 'PS2_LANGUAGE',
        'PS2_SCALE', 'PS2_ROAD_AF', 'PS2_MIP_FILTER', 'PS2_PREWARM_ULTRA', 'PS2_INTERP_RANGE', 'PS2_TILE_THREAD', 'PS2_GPU_SUBMIT_THREAD', 'PS2_GPU_LOW_POWER', 'PS2_PAD_PROFILE',
        'PS2_WHEEL_FFB', 'PS2_WHEEL_FFB_INVERT', 'PS2_VU_LIVE_PRIORITY', 'PS2_VU_LIVE_JOBS',
        'PS2_GS_NATIVE32', 'PS2_GS_NATIVE_TRIANGLES', 'PS2_GS_DECODE_SPRITE', 'PS2_GS_TILE_BOUNDS'
    # The pinned SDK already contains this game's adaptations.
    $env:PS2_GS_PCSX2 = '0'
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
    $readyMessage = 'progress 1.0 Ready to play'
    if (!$Direct) {
        $warmOptions = @('--disc', $discPath, '--runner', $runner, '--compiler', $compiler,
            '--cache', $runtime, '--serial', $identity.serial, '--version', $identity.version)
        if ($Mode -eq 'Prepare') { $warmOptions += '--progress' }
        & (Get-TxrCommandPath $python) -B -I (Join-Path $PSScriptRoot 'Warm-Stage.py') @warmOptions
        if ($LASTEXITCODE) {
            Write-Warning 'TXRD warm-up did not finish. Live compilation remains available.'
            $readyMessage = 'progress 1.0 Setup complete. Cache preparation failed. First launch will compile during play.'
        }
        # The graphics driver compiles the shaders now and not behind a black window. Its result never stops the setup.
        $cardOptions = @('--disc', $discPath, '--runner', $runner, '--compiler', $compiler, '--cache', $runtime,
            '--revision', $runnerRevision, '--video', $identity.video)
        if ($Mode -eq 'Prepare') { $cardOptions += '--progress' }
        & (Get-TxrCommandPath $python) -B -I (Join-Path $PSScriptRoot 'Warm-Card.py') @cardOptions
        $global:LASTEXITCODE = 0
        $helperPath = Join-Path $PSScriptRoot 'Backend.ps1'
        if ($PSVersionTable.PSVersion.Major -le 5) { $helperPath = [Management.Automation.WildcardPattern]::Escape($helperPath) }
        . $helperPath
        Remove-OldBackends $setup $backend
    }
    if ($Mode -eq 'Prepare') {
        Write-Output $readyMessage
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
    # button layouts of controllers that SDL does not know
    if (!$env:PS2_PAD_LIST) { $env:PS2_PAD_LIST = Join-Path $root 'third_party/gamecontrollerdb/gamecontrollerdb.txt' }
    # this game does not pause by itself when its controller is lost, so it sees no empty port and need not set the controller up again
    if (!$env:PS2_PAD_EMPTY) { $env:PS2_PAD_EMPTY = '0' }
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
            # Full hitch tracing forces synchronous GPU submission.
            if ($info.EnvironmentVariables['PS2_GPU_SUBMIT_THREAD'] -in @('1', '2')) {
                $info.EnvironmentVariables['PS2_SDL_TIMING'] = '1'
            } else {
                $info.EnvironmentVariables['PS2_HITCH_LOG'] = '100'
            }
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
