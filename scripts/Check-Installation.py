"""Run Easy Setup and both player entry points with an owner's local PS2 ISO."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import zipfile


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_cache(data):
    markers = list((data / "cache").glob("*/*/.easy-setup-*"))
    require(len(markers) == 1, "Expected one completed warm-up in the fresh player profile")
    marker = markers[0]
    entries = marker.read_text(encoding="ascii").splitlines()
    files = []
    for entry in entries:
        if entry == "static-ee":
            continue
        path = (marker.parent / entry).resolve()
        require(path.parent.parent == marker.parent.resolve(), "Unexpected cache path")
        require(path.is_file() and (path.suffix == ".mark" or path.stat().st_size), "Incomplete cache")
        files.append(path)
    kinds = {path.parent.name for path in files if path.suffix == ".dll"}
    require("vu" in kinds and ("ee" in kinds or entries[0] == "static-ee"), "Missing EE or VU code")
    return marker, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="directory containing the EXE, ZIP and SHA256SUMS")
    parser.add_argument("disc", type=Path)
    parser.add_argument("work", type=Path, help="new local directory for the test, logs and compiled code")
    parser.add_argument("--setup-dir", type=Path, help="reuse a dedicated QA build tree for a faster run")
    args = parser.parse_args()
    folder = args.package.resolve(strict=True)
    disc = args.disc.resolve(strict=True)
    require(disc.is_file() and disc.suffix.lower() == ".iso", "Expected an extracted PS2 ISO")
    subprocess.run([sys.executable, "-B", Path(__file__).with_name("Check-Package.py"), folder], check=True)

    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    target = work / "Extracted [Win-64]"
    data = work / "Player Data [Win-64]"
    standalone = folder / "TXRDriftRecomp-Windows-x64.exe"
    version = subprocess.check_output([standalone, "--version"], text=True).split()[-1]
    with zipfile.ZipFile(folder / f"TXRDriftRecomp-v{version}-Windows-x64.zip") as archive:
        for name in (standalone.name, "recomplauncher.json"):
            archive.extract(name, target)
    profile = json.loads((target / "recomplauncher.json").read_text(encoding="utf-8"))

    def run(label, action, normal=False):
        section = profile[action]
        binary = standalone if normal else target / standalone.name
        require(section["program"] == [binary.name], "Wrong executable in the profile")
        command = [binary]
        values = {"{input:game}": disc, "{data}": data,
                  "{data}/cache/setup": args.setup_dir.resolve() if args.setup_dir else data / "cache/setup"}
        for arg in section["args"]:
            if normal and arg == "--direct":
                continue
            command.append(values.get(arg, arg))
        if action == "start":
            command.extend(["--no-save", "--headless", "--frame-limit", "200"])
        before = set((data / "logs").glob("runner-*.stderr.log"))
        log = work / f"{label}.log"
        print(label, flush=True)
        with log.open("xb") as output:
            result = subprocess.run(command, cwd=target, stdout=output, stderr=subprocess.STDOUT, timeout=3600)
        require(result.returncode == 0, f"{label} exited with {result.returncode}. See {log}")
        if action == "start":
            logs = set((data / "logs").glob("runner-*.stderr.log")) - before
            require(len(logs) == 1, f"Missing distinct runner log for {label}")
            text = logs.pop().read_text(errors="replace")
            require("stopped after 200 frames" in text and "frame limit reached" in text, "Early exit")
        require(not list(data.rglob("*.ps2")), "Unexpected persistent memory card")
        return verify_cache(data)

    marker, files = run("prepare", "prepare")
    run("direct", "start")
    # Move one library only inside the newly created test workspace. Never touch an existing save.
    victim = next(p for p in files if p.parent.name == "vu" and p.suffix == ".dll")
    require(data.resolve() in victim.parents, "Library outside the test profile")
    victim.rename(work / "held-vu.dll")
    run("repair", "prepare")
    stamp = marker.stat().st_mtime_ns
    run("portable", "start", normal=True)
    require(marker.stat().st_mtime_ns == stamp, "Portable play repeated a completed warm-up")
    print("Both entry points ran for 200 frames. The missing VU library triggered a successful repair.")


if __name__ == "__main__":
    main()
