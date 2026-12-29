"""The setup step that lets the graphics driver compile the shaders: what it starts, when it is left out, and that it never stops a setup."""
import contextlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("card", ROOT / "scripts/Warm-Card.py")
card = importlib.util.module_from_spec(spec)
spec.loader.exec_module(card)
GAME = "import os,sys;print('[gpu] Test Card (620.1) on Vulkan');print(sorted(k for k in os.environ if k.startswith(('PS2_','SDL_'))),sys.argv)"


class WarmCardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / "a folder" / "cache"

    def warm(self, *command, limit=30):
        return card.warm(list(command), self.cache, "clang++", limit)

    def main(self, *more, runner="missing", **settings):
        argv = ["Warm-Card.py", "--runner", runner, "--disc", "disc.iso", "--cache", str(self.cache), "--compiler", "clang++",
                "--revision", "r1", "--video", "PAL", *more]
        out = io.StringIO()
        with mock.patch.dict(os.environ, settings), mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            card.main()
        return out.getvalue()

    def test_a_working_card(self):
        with mock.patch.dict(os.environ, {"PS2_SCALE": "4", "PS2_GPU_BACKEND": "vulkan", "SDL_VIDEODRIVER": "x11", "DISPLAY": ":7"}):
            self.assertTrue(self.warm(sys.executable, "-c", GAME))
            self.assertEqual(card.environment(self.cache, "clang++")["DISPLAY"], ":7")
        text = (self.cache / "easy-setup-card.log").read_text()
        self.assertIn("'--frames', '2'", text)
        self.assertIn("PS2_GPU_BACKEND", text)
        self.assertNotIn("PS2_SCALE", text)
        self.assertEqual([p.name for p in self.cache.iterdir()], ["easy-setup-card.log"])  # its own folder is gone

    def test_no_card_or_a_crash(self):
        self.assertFalse(self.warm(sys.executable, "-c", "print('[gpu] no adapter for the best API')"))
        self.assertFalse(self.warm(sys.executable, "-c", GAME + ";sys.exit(3)"))

    def test_only_a_software_adapter(self):
        text = "print('[gpu] Vulkan has only a software adapter (llvmpipe on Linux): not used');print('[gs] WebGPU unavailable, using the software renderer')"
        self.assertIsNone(self.warm(sys.executable, "-c", text))
        self.assertFalse(self.warm(sys.executable, "-c", GAME + ";print('[gpu] mipmap draw program FAILED')"))
        with mock.patch.object(card, "warm", return_value=None):
            self.assertIn("The processor will draw the picture", self.main("--progress"))

    def test_a_mac_needs_no_metal_window(self):
        for system in ("darwin", "linux", "win32"):
            with mock.patch.object(sys, "platform", system):
                self.assertEqual("PS2_SDL_RENDERER" in card.environment(self.cache, "clang++"), system == "darwin", system)

    def test_a_driver_that_never_ends(self):
        start = time.monotonic()
        self.assertFalse(self.warm(sys.executable, "-c", GAME + ";sys.stdout.flush();import time;time.sleep(60)", limit=2))
        self.assertLess(time.monotonic() - start, 30)

    def test_the_setup_goes_on_and_a_start_tries_only_once(self):
        self.assertIn("was not prepared", self.main("--progress"))  # the program is missing: no marker
        self.assertIn("was not prepared", self.main())
        with mock.patch.object(card, "warm", return_value=False):
            self.assertIn("was not prepared", self.main())
        self.assertEqual(self.main(), "")
        self.assertIn("progress 0.99", self.main("--progress"))

    def test_the_software_renderer_needs_no_card(self):
        self.assertEqual(self.main("--progress", PS2_GS="soft"), "")

    def test_every_launcher_has_the_step(self):
        for name in ("AppRun", "Run-Windows.ps1", "Package-Linux.sh", "New-WindowsRelease.ps1"):
            self.assertIn("Warm-Card.py", (ROOT / "scripts" / name).read_text(encoding="utf-8-sig"), name)


class SetupGoesOnTests(unittest.TestCase):
    """The opening caches only save time later: a warm-up that fails or runs out of time on a slow PC must not stop the setup."""

    @unittest.skipUnless(os.name == "posix", "AppRun is a Linux script")
    def test_failed_warm_up_does_not_stop_apprun(self):
        text = (ROOT / "scripts/AppRun").read_text(encoding="utf-8")
        block = text[text.index("ready_message="):text.index("    # This version is ready")] + 'fi\necho "$ready_message"'
        self.assertIn("Warm-Stage.py", block)
        self.assertIn("Warm-Card.py", block)
        names = "direct=0 mode=prepare support=s disc=d runner=r runner_revision=r CXX=c cache=c serial=s disc_version=v video=NTSC"
        if " slot selector <" in text:  # only where the script itself sets them
            names += " selector=0 program=p"
        for status, message in ((0, "Ready to play"), (1, "Setup complete. Cache preparation failed. First launch will compile during play.")):
            script = f"set -euo pipefail; {names}; python3() {{ return {status}; }}\n{block}"
            result = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=False)
            self.assertEqual((result.returncode, result.stdout), (0, f"progress 1.0 {message}\n"), result.stderr)

    def test_windows_ends_with_the_message_of_apprun(self):
        text = (ROOT / "scripts/Run-Windows.ps1").read_text(encoding="utf-8-sig")
        messages = re.findall(r"\$readyMessage = '(.+)'", text)
        self.assertEqual(messages, re.findall(r"ready_message='(.+)'", (ROOT / "scripts/AppRun").read_text(encoding="utf-8")))
        self.assertEqual(len(messages), 2)
        failed = text[text.index("@warmOptions\n"):text.index("$cardOptions = ")]
        self.assertRegex(failed, r"if \(\$LASTEXITCODE\) \{\s+Write-Warning .+\s+\$readyMessage = 'progress 1.0 Setup complete")
        self.assertIn("Write-Output $readyMessage", text)

    def test_windows_start_sets_the_program_it_passes_on(self):
        text = (ROOT / "scripts/Run-Windows.ps1").read_text(encoding="utf-8-sig")
        self.assertEqual("--program" in text, "$program = " in text)


if __name__ == "__main__":
    unittest.main()
