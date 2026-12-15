"""Exercise the published CLI and Easy Setup archive without a game or network access."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main(folder):
    folder = folder.resolve()
    name = "TXRDriftRecomp-Windows-x64.exe"
    player = folder / name
    profile = json.loads((folder / "recomplauncher.json").read_text(encoding="utf-8"))
    version = subprocess.check_output([player, "--version"], text=True).strip().split()[-1]
    archive = folder / f"TXRDriftRecomp-v{version}-Windows-x64.zip"
    sums = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for path in (player, archive):
        require(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name in sums, "Wrong digest")
    for action in ("prepare", "start"):
        require(name in profile[action]["program"], "Profile does not launch the packaged file")

    with tempfile.TemporaryDirectory(prefix="Tokyo [release-test] ") as tmp:
        target = Path(tmp)
        with zipfile.ZipFile(archive) as source:
            require(sorted(source.namelist()) == sorted([name, "recomplauncher.json"]), "Unexpected ZIP contents")
            for member in source.namelist():
                require(source.read(member) == (folder / member).read_bytes(), "Member differs from standalone file")
            source.extractall(target)
        binary = target / name
        disc = target / "Sample [non-game].iso"
        disc.write_bytes(b"Invalid disc for argument tests")
        user = target / "User Data [release-test]"
        paths = ["--disc", str(disc), "--data-dir", str(user), "--setup-dir", str(target / "Empty [setup-dir]")]

        def run(args, expected):
            proc = subprocess.run([binary, *args], cwd=target, capture_output=True, timeout=30)
            require(proc.returncode == expected, f"{args} returned {proc.returncode}: {proc.stderr!r}")
            return proc.stdout + proc.stderr

        require(b"--controller-layout" in run(["--help"], 0), "Help text is missing the racing layout")
        run(["--vsync", "invalid", *paths], 2)
        for size in ("319x240", "320x239", "7681x4320", "7680x4321", "1920x1080px"):
            run(["--direct", "--window-size", size, *paths], 2)
        for size in ("320x240", "3840X2160", "7680x4320"):
            run(["--direct", "--window-size", size, *paths], 3)
        run(["--controller-layout", "racing-triggers", "wheel", *paths], 2)
        run(["--direct", "--prepare", *paths], 2)
        for setting in profile["settings"]:
            for choice in setting["choices"]:
                text = run(["--direct", *paths, *choice["args"]], 3)
                require(b"--prepare" in text, "A setting did not reach the unprepared-install check")
        require(not list(user.rglob("*.ps2")), "CLI tests must not create saves")
    print("Verified portable EXE, ZIP members, checksums and all profile choices.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
