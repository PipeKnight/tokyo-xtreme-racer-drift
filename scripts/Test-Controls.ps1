[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$NativeDirectory,
    [Parameter(Mandatory)][string]$ToolsDirectory
)
$ErrorActionPreference = 'Stop'
$native = (Resolve-Path -LiteralPath $NativeDirectory).Path
$tools = (Resolve-Path -LiteralPath $ToolsDirectory).Path
$backend = Split-Path -Parent (Split-Path -Parent $native)
$compiler = Join-Path $tools 'llvm-mingw/bin/clang++.exe'
$testDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'local/controller-tests'
$null = [IO.Directory]::CreateDirectory($testDir)
$oldPath = $env:PATH
$oldProfile = $env:PS2_PAD_PROFILE
$oldForce = $env:PS2_WHEEL_FFB
Push-Location -LiteralPath $testDir
try {
    $env:PATH = "$tools\llvm-mingw\bin;$tools\cmake\bin;$tools\ninja;$backend\third_party\sdl2\bin;$oldPath"
    $env:PS2_WHEEL_FFB = 'trace'
    & "$tools/ninja/ninja.exe" -C $native -j 4 ps2padtest
    if ($LASTEXITCODE) { throw 'Guest pad test build failed.' }
    foreach ($profile in 'classic','racing-triggers','wheel') {
        $env:PS2_PAD_PROFILE = $profile
        & "$native/ps2padtest.exe" > "$profile.log"
        if ($LASTEXITCODE) { throw "Guest input checks failed. See $testDir\$profile.log" }
        Write-Output "$profile $(Get-Content -LiteralPath "$profile.log" -Tail 1)"
    }
    foreach ($test in 'Feedback','Motor') {
        $output = Join-Path $testDir "test-$test.exe"
        & $compiler -std=c++20 "-I$backend/runtime/include" "-I$backend/runtime/src/iop" "-I$backend/host" "-I$backend/third_party/sdl2/include/SDL2" "$PSScriptRoot/Test-Wheel$test.cpp" -o $output
        if ($LASTEXITCODE) { throw "Compilation failed for $test." }
        & $output
        if ($LASTEXITCODE) { throw "Failed $test checks." }
    }
} finally {
    $env:PATH = $oldPath
    $env:PS2_PAD_PROFILE = $oldProfile
    $env:PS2_WHEEL_FFB = $oldForce
    Pop-Location
}
