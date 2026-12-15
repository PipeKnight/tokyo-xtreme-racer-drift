[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Disc,
    [switch]$WithSetup,
    [switch]$MeasurePacing,
    [switch]$RecordGameAudio,
    [ValidateSet('Auto','On','Off')][string]$VSync = 'Auto',
    [ValidatePattern('^[0-9]{3,4}x[0-9]{3,4}$')][string]$WindowSize = '1280x720',
    [switch]$VirtualWheel,
    [switch]$Replay,
    [string]$SetupDirectory,
    [string]$ToolsDirectory,
    [ValidateRange(1,4)][int]$RenderScale = 1,
    [ValidateSet('classic','racing-triggers','wheel')][string]$ControllerLayout = 'classic'
)

$ErrorActionPreference = 'Stop'
# Fixed guest button events do not exercise host controller hardware.
$root = Split-Path -Parent $PSScriptRoot
$session = Join-Path $root ('local/qa/' + [guid]::NewGuid().ToString('N'))
$frames = @(2980,4200,7260,8500,9200,11900)
$options = @{
    Disc = $Disc
    DataDirectory = $session
    Mode = 'Play'
    Headless = $true
    Direct = !$WithSetup
    TestClock = 1700000000
    FrameLimit = ($frames[-1] + 30)
    CaptureFrame = $frames
    RenderScale = $RenderScale
    ControllerLayout = $ControllerLayout
    Press = ('500:start:15 960:start:15 1660:start:12 2250:cross:12 2760:right:10 3020:cross:12 3430:cross:10 3900:cross:10 4250:cross:10 4670:cross:10 5100:cross:12 5500:cross:12 5920:cross:10 6400:cross:12 6900:cross:12 7400:cross:12 7550:cross:1700 9270:square:300 9710:cross:2000' -split ' ')
}
if ($Replay) {
    # Save the completed Category Challenge replay on a fresh test card.
    $options.Press += ('12190:right:10 12400:cross:10 13180:cross:12 14060:up:10 14160:cross:12 16360:up:10 16450:cross:12' -split ' ')
    $frames += 12360,13070,13990,14700,16270,17450,18670
    $options.FrameLimit = $frames[-1] + 30
    $options.CaptureFrame = $frames
}
if ($SetupDirectory) { $options.SetupDirectory = $SetupDirectory }
if ($ToolsDirectory) { $options.ToolsDirectory = $ToolsDirectory }

if ($WithSetup) {
    # Never label a live-compilation fallback as a warmed test.
    $options.WarningAction = 'Stop'
}
Write-Host "Fresh test profile: $session"
if ($RecordGameAudio -and !$MeasurePacing) { throw 'Use -RecordGameAudio with -MeasurePacing.' }
if ($MeasurePacing -and $VirtualWheel) { throw 'The virtual wheel test uses uncapped frame capture. Run pacing separately.' }
if ($MeasurePacing) {
    $options.Headless = $false
    $options.Remove('CaptureFrame')
    $options.MeasurePacing = $true
    $options.RecordGameAudio = $RecordGameAudio
    $options.WindowSize = $WindowSize
    $options.VSync = $VSync
}
if ($VirtualWheel) {
    if ($Replay) { throw 'Run the virtual wheel route separately.' }
    & (Join-Path $PSScriptRoot 'Test-VirtualWheel.ps1') -Options $options -Drive 7550 -Brake 7890 -End 8350
    return
}
& (Join-Path $PSScriptRoot 'Run-Windows.ps1') @options
$logs = @(Get-ChildItem -LiteralPath "$session/logs" -Filter '*.stderr.log' -File)
if ($logs.Count -ne 1 -or !(Select-String -LiteralPath $logs[0].FullName -SimpleMatch "stopped after $($options.FrameLimit) frames" -Quiet)) {
    throw 'The guest did not reach the requested frame limit.'
}
$waits = @(Select-String -LiteralPath $logs[0].FullName -Pattern '\[ee-live .*game waits')
$mode = if ($WithSetup) { 'setup requested' } else { 'cold profile' }
Write-Host "Blocking EE compilations during play ($mode): $($waits.Count)"
if ($MeasurePacing) {
    $timings = @((Get-ChildItem -LiteralPath "$session/logs" -Filter '*.frames.csv' -File))
    $sound = @(Select-String -LiteralPath $logs[0].FullName -Pattern '^\[audio\] the device got ')
    if ($timings.Count -ne 1 -or $timings[0].Length -lt 100 -or !$sound.Count -or
        (Select-String -LiteralPath $logs[0].FullName -Pattern 'PS2_NO_LIMIT is set|PS2_NO_LIMIT=1')) {
        throw 'Missing frame timing or audio summary, or speed limiter disabled.'
    }
    if ($RecordGameAudio) {
        $wav = @(Get-ChildItem -LiteralPath "$session/logs" -Filter '*.heard.wav' -File)
        if ($wav.Count -ne 1 -or $wav[0].Length -le 44) { throw 'Game audio was not captured.' }
        Write-Host "Local game audio: $($wav[0].FullName)"
    }
    Write-Host $sound[-1].Line
    Write-Output "Frame times: $($timings[0].FullName)"
    Write-Output 'Timing run only. Repeat without -MeasurePacing for images and save verification.'
    return
}
foreach ($n in $frames) {
    $file = Join-Path "$session/frames" ('frame_{0:D5}.ppm' -f $n)
    if (!(Test-Path -LiteralPath $file -PathType Leaf) -or (Get-Item -LiteralPath $file).Length -lt 16) {
        throw "Missing or incomplete capture at frame $n"
    }
}
if ($Replay) {
    $cards = @(Get-ChildItem -LiteralPath $session -Filter 'txrd-*.ps2' -File)
    if ($cards.Count -ne 1 -or !(Select-String -LiteralPath $logs[0].FullName -SimpleMatch 'card file written' -Quiet)) {
        throw 'No card write was recorded. Review the result and save prompts.'
    }
    $reload = [IO.Directory]::CreateDirectory((Join-Path $session 'reload')).FullName
    Copy-Item -LiteralPath $cards[0].FullName -Destination $reload
    $options.DataDirectory = $reload
    $options.Direct = $true
    $options.FrameLimit = 11800
    # Open Replay Theater and play the saved Category Challenge entry.
    $options.Press = ('500:start:15 960:start:15 1660:start:12 2250:cross:12 2760:left:10 2980:left:10 3250:cross:10 3720:cross:10 4290:cross:10 4930:right:10 5230:cross:12 5700:cross:12 6100:cross:12' -split ' ')
    $options.CaptureFrame = @(3190,4130,5170,5580,6580,6970,7530,8060,8630,9340,10150,11200,11700)
    & (Join-Path $PSScriptRoot 'Run-Windows.ps1') @options
    $reloadLogs = @(Get-ChildItem -LiteralPath "$reload/logs" -Filter '*.stderr.log' -File)
    if ($reloadLogs.Count -ne 1 -or
        !(Select-String -LiteralPath $reloadLogs[0].FullName -SimpleMatch 'stopped after 11800 frames' -Quiet) -or
        !(Select-String -LiteralPath $reloadLogs[0].FullName -Pattern '[1-9][0-9]* page reads, 0 page writes' -Quiet)) {
        throw 'Expected a separate boot reading the copied card without overwriting it.'
    }
    $copy = Join-Path $reload $cards[0].Name
    if ((Get-FileHash -LiteralPath $cards[0].FullName).Hash -ne (Get-FileHash -LiteralPath $copy).Hash) {
        throw 'Reload changed the copied card.'
    }
    foreach ($n in $options.CaptureFrame) {
        $path = Join-Path "$reload/frames" ('frame_{0:D5}.ppm' -f $n)
        if (!(Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -lt 16) {
            throw "Missing or incomplete reload capture at frame $n"
        }
    }
    Write-Output "Compare the SP result in $session/frames with the saved time and replay playback in $reload/frames."
    return
}
Write-Output "Capture complete. Review Category Challenge, Mira, Hakone, SP result and replay menu in $session/frames."
