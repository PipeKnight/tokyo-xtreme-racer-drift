"""Check the direct launcher contract without mounting a game or invoking a compiler."""

import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts"
DIRECT = runpy.run_path(str(SCRIPT / "Run-PreparedWindows.py"))
SETUP = (SCRIPT / "Run-Windows.ps1").read_text(encoding="utf-8")
PROFILE = json.loads((ROOT / "recomplauncher.json").read_text(encoding="utf-8"))


class ReleaseTests(unittest.TestCase):
    def test_revision_and_ready_file(self):
        revision = DIRECT["RUNNER_REVISION"]
        self.assertIn(f"$runnerRevision = '{revision}'", SETUP)
        self.assertIn(DIRECT["BACKEND_REVISION"], SETUP)
        self.assertIn(f".{revision.split('-')[0]}-ready", SETUP)

    def test_controller_choices_are_independent(self):
        choices = next(s for s in PROFILE["settings"] if s["id"] == "controller-layout")["choices"]
        self.assertEqual([opt["args"] for opt in choices],
                         [["--controller-layout", mode] for mode in ("classic", "racing-triggers", "wheel")])

    def test_profile_name_matches_windows_product(self):
        launcher = (SCRIPT / "TXRDriftRecomp.cs").read_text(encoding="utf-8")
        self.assertIn(f'AssemblyProduct("{PROFILE["name"]}")', launcher)

    def test_profile(self):
        self.assertEqual(PROFILE["start"]["program"], PROFILE["prepare"]["program"])
        self.assertIn("--prepare", PROFILE["prepare"]["args"])
        self.assertIn("--direct", PROFILE["start"]["args"])
        # Play opens the game without our disc picker. RecompLauncher counts this as Straight to Game.
        self.assertEqual(PROFILE["start"]["opens"], "game")
        self.assertNotIn("--direct", PROFILE["prepare"]["args"])
        for step in ("start", "prepare"):
            for name in ("{data}", "{data}/cache/setup", "{input:game}"):
                self.assertIn(name, PROFILE[step]["args"])

    def test_disc_identity(self):
        game = next(item for item in PROFILE["inputs"] if item["id"] == "game")
        self.assertNotIn("dumps", game)
        self.assertEqual(game["check"], {
            "iso9660": "BUILD.TOC",
            "ids": ["SLUS-21236", "SLPM-65246", "SLKA-25063"],
        })

    def test_incomplete_or_stale_setup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(SetupDirectory=root, DataDirectory=root, ToolsDirectory=None)
            slot = "test-runner"
            folder = root / "build" / ("native-" + slot)
            compiler = root / "portable/llvm-mingw/bin/clang++.exe"
            folder.mkdir(parents=True)
            compiler.parent.mkdir(parents=True)
            for file in (compiler, folder / "ps2run.exe", folder / "SDL2.dll"):
                file.touch()
            prefix = DIRECT["RUNNER_REVISION"].split("-")[0]
            marker = folder / f".{prefix}-ready"
            for previous in (None, "outdated"):
                if previous:
                    marker.write_text(previous, encoding="utf-8")
                with patch("subprocess.run") as run:
                    with self.assertRaisesRegex(OSError, "--prepare"):
                        DIRECT["launch"](args, root / "disc.iso", root, {}, slot)
                    run.assert_not_called()

    def test_ps2nr_sdk_in_package(self):
        sdk = runpy.run_path(str(SCRIPT / "ps2nr_sdk.py"))
        digest = sdk["SHA256"]
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(DIRECT["BACKEND_REVISION"], sdk["REV"])
        self.assertIn(digest.upper(), SETUP)
        self.assertIn(digest[:12], (SCRIPT / "Run-PreparedWindows.py").read_text())
        self.assertIn(digest.upper(), (SCRIPT / "New-WindowsRelease.ps1").read_text())
        self.assertIn(digest, (SCRIPT / "AppRun").read_text())
        self.assertNotIn("apply --no-index", SETUP)

    def test_no_changed_execution_policy(self):
        self.assertNotIn("Bypass", (SCRIPT / "TXRDriftRecomp.cs").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
