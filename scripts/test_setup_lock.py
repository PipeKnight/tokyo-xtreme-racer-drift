"""Verify Windows setup locking without a PS2 image or compiler downloads."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows file sharing semantics")
class SetupLockTests(unittest.TestCase):
    def test_wait_then_resume_without_removing_lock(self):
        shells = [exe for name in ("powershell.exe", "pwsh.exe") if (exe := shutil.which(name))]
        self.assertTrue(shells)
        for shell in shells:
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                disc = root / "placeholder.iso"
                disc.touch()
                lock = root / ".setup.lock"
                lock.write_bytes(b"fixture")
                log = root / "launch.log"
                command = [shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File",
                           Path(__file__).with_name("Run-Windows.ps1"), "-Disc", disc,
                           "-SetupDirectory", root, "-Direct", "-Headless", "-NoSave"]
                with lock.open("rb") as held, log.open("wb") as stream:
                    proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT)
                    try:
                        deadline = time.monotonic() + 30
                        while proc.poll() is None and time.monotonic() < deadline:
                            if b"Waiting for the other setup" in log.read_bytes():
                                break
                            time.sleep(0.1)
                        self.assertIn(b"Waiting for the other setup", log.read_bytes())
                        self.assertIsNone(proc.poll())
                        self.assertFalse((root / "temp").exists())
                        held.close()
                        # A missing backend is the expected next check on this empty setup.
                        self.assertNotEqual(proc.wait(timeout=20), 0)
                        self.assertIn(b"Run Prepare before launching", log.read_bytes())
                        self.assertEqual(lock.read_bytes(), b"fixture")
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                        proc.wait(timeout=10)
