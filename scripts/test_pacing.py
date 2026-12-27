"""Verify the timing route independently of disc files and the native runner."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class PacingTests(unittest.TestCase):
    def test_timing_route(self):
        shells = [path for name in ("pwsh", "powershell") if (path := shutil.which(name))]
        if not shells:
            self.skipTest("PowerShell unavailable")
        here = Path(__file__).parent
        scratch = here.parent / "local"
        scratch.mkdir(exist_ok=True)
        for shell in shells:
            with self.subTest(shell=shell), tempfile.TemporaryDirectory(dir=scratch) as work:
                scripts = Path(work) / "scripts"
                scripts.mkdir()
                route = scripts / "Test-Route.ps1"
                shutil.copyfile(here / route.name, route)
                # Reuse the runner's actual parameter definitions. No player data or game involved.
                source = (here / "Run-Windows.ps1").read_text(encoding="utf-8")
                guard = source[:source.index("$root = Split-Path -Parent $PSScriptRoot")]
                (scripts / "Run-Windows.ps1").write_text(guard + r"""
if (!$MeasurePacing -or !$RecordGameAudio -or $VSync -ne 'Off' -or
    $WindowSize -ne '1440x900' -or $Direct -or !$Press.Count -or $FrameLimit -lt 1000) {
    throw 'Unexpected timing arguments'
}
$dir = [IO.Directory]::CreateDirectory((Join-Path $DataDirectory 'logs')).FullName
[IO.File]::WriteAllText("$dir/test.stderr.log", "[ee] stopped after $FrameLimit frames, frame limit reached" + [Environment]::NewLine + "[audio] the device got 1 s of sound")
[IO.File]::WriteAllText("$dir/test.frames.csv", ('x' * 128))
[IO.File]::WriteAllText("$dir/test.heard.wav", ('x' * 64))
""", encoding="utf-8")
                command = [shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
                           "-File", str(route),
                           "-Disc", "unused.iso", "-MeasurePacing", "-WithSetup",
                           "-RecordGameAudio", "-VSync", "Off", "-WindowSize", "1440x900"]
                run = subprocess.run(command, cwd=work, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, timeout=30)
                self.assertEqual(run.returncode, 0, run.stdout)
                self.assertIn(b"Timing run only", run.stdout)

    def test_measurement_preserves_gpu_submission(self):
        shells = [path for name in ("pwsh", "powershell") if (path := shutil.which(name))]
        if not shells:
            self.skipTest("PowerShell unavailable")
        source = Path(__file__).with_name("Run-Windows.ps1").read_text(encoding="utf-8-sig")
        start = source.index("        if ($MeasurePacing) {", source.index("$info.UseShellExecute = $false"))
        guard = source[start:source.index("        if ($VirtualWheelTest)", start)]
        command = r"""
$ErrorActionPreference = 'Stop'
$logs = (Get-Location).Path
$started = 'test'
$MeasurePacing = $true
$RecordGameAudio = $true
foreach ($worker in @('0', '1', '2')) {
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.EnvironmentVariables.Clear()
    $info.EnvironmentVariables['PS2_GPU_SUBMIT_THREAD'] = $worker
""" + guard + r"""
    $vars = $info.EnvironmentVariables
    if (!$vars['PS2_FRAME_LOG'] -or !$vars['PS2_AUDIO_HEARD']) { throw 'Missing captures' }
    if ($worker -eq '0') {
        if ($vars['PS2_HITCH_LOG'] -ne '100') { throw 'Synchronous timing lost' }
    } elseif ($vars.ContainsKey('PS2_HITCH_LOG') -or $vars['PS2_SDL_TIMING'] -ne '1') {
        throw "Timing disabled submit mode $worker"
    }
}
exit 0
"""
        for shell in shells:
            with self.subTest(shell=shell):
                result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", command],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout)
