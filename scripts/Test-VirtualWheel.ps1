[CmdletBinding()]
param(
    [Parameter(Mandatory)][hashtable]$Options,
    [Parameter(Mandatory)][int]$Drive,
    [Parameter(Mandatory)][int]$Brake,
    [Parameter(Mandatory)][int]$End
)
$ErrorActionPreference = 'Stop'
$session = $Options.DataDirectory
if (Test-Path -LiteralPath $session) { throw 'Use a fresh test directory.' }
$null = [IO.Directory]::CreateDirectory($session)

# Match SDL2's built-in "ps2run virtual controller 0" on Windows.
# Use stick axes as pedals so a gamepad trigger fallback cannot pass this test.
$id = 'ff00755170733272756e207669007601-0'
$profile = @(
    'wheel-v1 0 100'
    "$id 0 0 -32768"
    "$id 0 0 32767"
    "$id 3 0 32767"
    "$id 1 0 32767"
    "$id 9 0 0"
    "$id 10 0 0"
    "$id 1 0 0"
    "$id 0 0 0"
    "$id 6 0 0"
)
$steps = @(
    "$($Drive - 2) plug 0"
    "$Drive axis 0 righty 16384 300"
    "$($Drive + 20) axis 0 leftx -32768 5"
    "$($Drive + 30) axis 0 leftx 32767 5"
    "$($Drive + 300) axis 0 righty 32767 $($Brake - $Drive - 315)"
    "$Brake axis 0 lefty 32767 $($End - $Brake - 15)"
    "$($End - 65) unplug 0"
    "$($End - 60) plug 0"
    "$($End - 47) axis 0 lefty 28000 20"
    "$($End - 18) unplug 0"
)
[IO.File]::WriteAllLines("$session/wheel.ini", [string[]]$profile, [Text.Encoding]::ASCII)
[IO.File]::WriteAllLines("$session/virtual-wheel.txt", [string[]]$steps, [Text.Encoding]::ASCII)
$Options.Press = @($Options.Press | Where-Object { [int]($_.Split(':')[0]) -lt $Drive })
$Options.ControllerLayout = 'wheel'
$Options.VirtualWheelTest = $true
$Options.Headless = $false
$Options.FrameLimit = $End
$Options.CaptureFrame = @(($Drive - 1),($Drive + 299),($Brake - 1),($End - 81))
& (Join-Path $PSScriptRoot 'Run-Windows.ps1') @Options

$logs = @(Get-ChildItem -LiteralPath "$session/logs" -Filter '*.stderr.log' -File)
if ($logs.Count -ne 1) { throw 'Expected a single driving log.' }
$log = $logs[0].FullName
if (!(Select-String -LiteralPath $log -SimpleMatch "stopped after $End frames" -Quiet)) {
    throw 'The guest did not reach the frame limit.'
}
if (Select-String -LiteralPath $log -Pattern 'compiler stopped with code|linker stopped with code|did not finish compiling' -Quiet) {
    throw "Compilation failed during the wheel test. Review $log."
}
# Verify both angles with the accelerator held, release on unplug and input after reconnect.
$expect = @(
    "$Drive 4000 128 0 128"
    "$($Drive + 20) 4000 0 0 128"
    "$($Drive + 25) 4000 128 0 128"
    "$($Drive + 30) 4000 255 0 128"
    "$($Drive + 35) 4000 128 0 128"
    "$($Drive + 300) 4000 128 0 255"
    "$($Brake - 15) 0000 128 0 0"
    "$Brake 8000 128 255 0"
    "$($End - 65) 0000 128 0 0"
    "$($End - 47) 8000 128 218 0"
    "$($End - 27) 0000 128 0 0"
)
$pattern = '^\[pad\] frame (\d+) port 1 buttons (\w+) .*?, left stick (\d+) 128, right stick 128 128, lt (\d+) rt (\d+)$'
$actual = @(foreach ($hit in Select-String -LiteralPath $log -Pattern $pattern) {
    $parts = $hit.Matches[0].Groups
    if ([int]$parts[1].Value -ge $Drive) { $parts[1..5].Value -join ' ' }
})
if (($expect -join ',') -ne ($actual -join ',')) {
    throw "Wheel input mismatch. Check SDL identity, timing and other connected inputs in $log. Observed $actual"
}
foreach ($n in $Options.CaptureFrame) {
    $file = Join-Path "$session/frames" ('frame_{0:D5}.ppm' -f $n)
    if ((Get-Item -LiteralPath $file -ErrorAction Stop).Length -lt 16) { throw "Incomplete capture $n" }
}
$fx = @(Select-String -LiteralPath $log -Pattern '\[wheel-usb\] \d+ FX ')
$live = @($fx | Where-Object { $_.Line -notmatch ' blocked' })
Write-Output "Wheel input passed. USB commands outside startup blocking: $($live.Count) of $($fx.Count)."
Write-Output "Check speed before and during braking in $session/frames. No physical motor was armed."
