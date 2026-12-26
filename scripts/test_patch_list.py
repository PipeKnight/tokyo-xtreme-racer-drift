"""Windows names every patch, Linux and macOS read the same list from BackendPatches.txt.

Windows also keeps the patched sources of the version before and takes the released patches off to see which are there. A released patch that
changes, moves or goes makes that update fail, so a change to one is a new patch at the end of the list."""
import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
# After each release: the number of patches in it and what released() prints for them.
RELEASED = (59, "da73064c858d041de9081a0980ab7fe18ee6075fe55d8c2607568112a43d62b7")  # v0.1.18


def listed():
    script = (ROOT / "scripts/Run-Windows.ps1").read_text(encoding="utf-8-sig")
    return re.findall(r"'([\w.-]+\.patch)'", script.split("$patches = @(", 1)[1].split("')", 1)[0] + "'")


def released(count):
    digest = hashlib.sha256()
    for name in listed()[:count]:
        digest.update(name.encode() + b"\n" + (ROOT / "patches" / name).read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


class PatchListTests(unittest.TestCase):
    def test_every_patch_is_named(self):
        named = listed()
        if (ROOT / "scripts/BackendPatches.txt").exists():
            self.assertEqual((ROOT / "scripts/BackendPatches.txt").read_text().split(), named)
        self.assertEqual(sorted(named), sorted(path.name for path in (ROOT / "patches").glob("*.patch")))

    def test_released_patches_stay_as_they_are(self):
        self.assertEqual(released(RELEASED[0]), RELEASED[1], "a released patch changed; put the change into a new patch at the end")


if __name__ == "__main__":
    unittest.main()
