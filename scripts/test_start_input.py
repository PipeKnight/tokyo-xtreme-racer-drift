"""A launcher can hand on an unusable standard input. The game and the steps of the setup have to start all the same."""
import ast
import contextlib
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).parent


class StartInputTests(unittest.TestCase):
    def test_every_start_with_redirected_output_names_its_input(self):
        # Windows duplicates the inherited input as soon as one stream is redirected, and refuses that for a stale one.
        seen = 0
        for name in ("Run-PreparedWindows.py", "Warm-Card.py", "Warm-Programs.py", "Warm-Stage.py"):
            for node in ast.walk(ast.parse((SCRIPTS / name).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                        and node.func.value.id == "subprocess" and node.func.attr in ("run", "Popen", "call", "check_call", "check_output"):
                    names = {keyword.arg for keyword in node.keywords}
                    if node.func.attr == "check_output" or names & {"stdout", "stderr", "capture_output"}:
                        seen += 1
                        self.assertTrue(names & {"stdin", "input"}, f"{name}:{node.lineno}")
        self.assertTrue(seen)

    @unittest.skipUnless(os.name == "nt", "Windows hands the input on by its number")
    def test_the_game_starts_with_a_stale_input(self):
        import _winapi
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.SetStdHandle.argtypes = [wintypes.DWORD, wintypes.HANDLE]
        kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [wintypes.DWORD], wintypes.HANDLE
        standard_input, process = 0xFFFFFFF6, _winapi.GetCurrentProcess()

        def stale_handle():
            # Error 50 belongs to a handle that cannot be duplicated, error 6 to a number without one. Players saw 50.
            unused = 0
            for handle in range(4, 4000, 4):
                try:
                    _winapi.CloseHandle(_winapi.DuplicateHandle(process, handle, process, 0, 1, _winapi.DUPLICATE_SAME_ACCESS))
                except OSError as error:
                    if error.winerror == 50:
                        return handle
                    unused = handle
            return unused

        real, started = subprocess.run, []

        def run(command, **options):
            # Everything as the launcher asks for it, only with Python in place of the game.
            started.append(real([sys.executable, "-I", "-c", "print('started')"], **options))
            return started[-1]

        before = kernel.GetStdHandle(standard_input)
        kernel.SetStdHandle(standard_input, stale_handle())
        try:
            with self.assertRaises(OSError):  # the fault itself
                real([sys.executable, "-I", "-c", ""], stdout=subprocess.PIPE)
            self.launch(run)
        finally:
            kernel.SetStdHandle(standard_input, before)
        self.assertEqual([result.returncode for result in started], [0])

    def launch(self, run):
        module = runpy.run_path(str(SCRIPTS / "Run-PreparedWindows.py"))
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            build = folder / "build/native-local-runner"
            build.mkdir(parents=True)
            (build / ".txrd-ready").write_text(module["RUNNER_REVISION"])
            for file in ("ps2run.exe", "SDL2.dll"):
                (build / file).touch()
            compiler = folder / "portable/llvm-mingw/bin/clang++.exe"
            compiler.parent.mkdir(parents=True)
            compiler.touch()
            compiler.with_name("libwinpthread-1.dll").write_bytes(b"fixture")
            args = SimpleNamespace(SetupDirectory=folder, DataDirectory=folder, ToolsDirectory=None, RenderScale="1", WindowSize=None,
                                   Fullscreen=False, VSync="auto", Headless=False, Presentation="standard", ControllerLayout=None,
                                   NoSave=True, FrameLimit=0, Widescreen=False, WideCamera=False)
            identity = dict(serial="TEST-00000", version="1.00", video="NTSC")
            with contextlib.redirect_stdout(io.StringIO()), patch.object(subprocess, "run", run):
                self.assertEqual(module["launch"](args, folder / "game.iso", folder, identity, "local-runner"), 0)


if __name__ == "__main__":
    unittest.main()
