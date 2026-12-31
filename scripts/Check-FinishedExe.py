"""Does the finished EXE set the game up on a real Windows? With a made-up disc, up to the first step of the compiler.

  Check-FinishedExe.py EXE [--over OLD.exe ...] [--work FOLDER] [--needs-compiler]

The EXE is marked as downloaded, as a browser does it. It runs as RecompLauncher starts it (--prepare) and as a double-click does once a disc is chosen.
--over: an older EXE sets the same folder up first, once broken off at the tools and once up to the compiler, then the new one goes over it.
The tools come from their own sites, about 300 MB. The site of BusyBox refuses GitHub's machines or does not answer them: there the setup ends at that tool, and without
--needs-compiler this counts as passed when all the others were installed. No game data.
After my WRC Rally Evolved port (655d29b)."""
import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

PROGRAM = "SLUS_212.36"
VIDEO = "NTSC"
FILES = ("BUILD.TOC", "BUILD.DAT", "MOV/MV1/KAIDO_OP.PSS")  # what the check of the disc looks for besides the boot program
OTHER_TOOLS = ("llvm-mingw", "cmake", "ninja", "python", "mingit")
TOOLS_STEP = r"first setup|usually takes|Restoring |Build tool|^  (\d+ of \d+ MB|checksum|unpacking|checking|setting up|trying again)"
COMPILER = r"\[[1-9]\d*/\d+\] (Building|Linking)|progress 0\.[2-9]\d* (Building|Compiling)"


def disc(path):
    """An ISO 9660 image with the files that Inspect-Disc.py looks for. The boot program returns at once."""
    code = struct.pack("<4I", 0x03E00008, 0, 0, 0)  # jr ra
    elf = (b"\x7fELF\x01\x01\x01" + bytes(9) + struct.pack("<HHIIIIIHHHHHH", 2, 8, 1, 0x100000, 52, 0, 0x20924001, 52, 32, 1, 40, 0, 0)
           + struct.pack("<8I", 1, 0x80, 0x100000, 0x100000, len(code), len(code), 5, 0x80)).ljust(0x80, b"\0") + code

    def entry(name, sector, size, flags=0):
        body = struct.pack("<BB", 0, 0) + struct.pack("<I", sector) + struct.pack(">I", sector) + struct.pack("<I", size) + struct.pack(">I", size)
        body = body[1:] + bytes(7) + struct.pack("<BBB", flags, 0, 0) + struct.pack("<H", 1) + struct.pack(">H", 1) + struct.pack("<B", len(name)) + name
        body += b"\0" * (len(body) % 2 == 0)
        return struct.pack("<B", len(body) + 1) + body

    folders, files, content = {"": 18}, [], {18: b""}
    for name in sorted({f[:m.start()] for f in FILES for m in re.finditer("/", f)}):
        folders[name] = 18 + len(folders)
    at = 18 + len(folders)
    config = f"BOOT2 = cdrom0:\\{PROGRAM};1\r\nVER = 1.00\r\nVMODE = {VIDEO}\r\n".encode()
    for name, data in (("SYSTEM.CNF", config), (PROGRAM, elf), *((name, b"archive") for name in FILES)):
        files.append((name, at, len(data)))
        content[at] = data
        at += 1
    for name, sector in folders.items():
        inside = [(f.rpartition("/")[2].encode() + b";1", s, n, 0) for f, s, n in files if f.rpartition("/")[0] == name]
        inside += [(f.rpartition("/")[2].encode(), s, 2048, 2) for f, s in folders.items() if f and f.rpartition("/")[0] == name]
        parent = folders[name.rpartition("/")[0]]
        content[sector] = entry(b"\0", sector, 2048, 2) + entry(b"\1", parent, 2048, 2) + b"".join(entry(*one) for one in sorted(inside))
    volume = bytearray(2048)
    volume[:8] = b"\1CD001\1\0"
    volume[80:88] = struct.pack("<I", at) + struct.pack(">I", at)
    volume[120:132] = struct.pack("<H", 1) + struct.pack(">H", 1) + struct.pack("<H", 1) + struct.pack(">H", 1) + struct.pack("<H", 2048) + struct.pack(">H", 2048)
    volume[156:190] = entry(b"\0", 18, 2048, 2)
    content[16], content[17] = bytes(volume), b"\xffCD001\1"
    path.write_bytes(b"".join(content.get(n, b"").ljust(2048, b"\0") for n in range(at)))


def only_busybox_refused(said, tools):
    """Did the setup end because BusyBox's site refuses this machine or does not answer it, with every other tool in its place in the folder TOOLS?"""
    end = re.sub(r"\s", "", "\n".join(said.splitlines()[-60:]))  # PowerShell breaks long lines anywhere, also inside a word
    refused = re.search(r"Couldnotreachhttps://frippery\.org/\S{0,300}?(\(403\)|\(429\)|\(5\d\d\)|Unabletoconnect|timedout)", end) is not None
    return refused and all((tools / name / ".installed").is_file() for name in OTHER_TOOLS)


def run(exe, arguments, until, launcher, log, limit=3600):
    """Starts the EXE and ends it with everything behind it when a line fits UNTIL. Returns what it said and whether that line came."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMPLAUNCHER", "PS2_"))}
    if launcher:
        env["RECOMPLAUNCHER"] = "1"
    process = subprocess.Popen([str(exe), *map(str, arguments)], env=env, cwd=exe.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")

    def end():
        subprocess.run([Path(os.environ["SystemRoot"]) / "System32/taskkill.exe", "/PID", str(process.pid), "/T", "/F"], stdin=subprocess.DEVNULL, capture_output=True)
    watch = threading.Timer(limit, end)
    watch.start()
    said, reached, begin = [], False, time.monotonic()
    for line in process.stdout:
        said.append(line.rstrip())
        if re.search(TOOLS_STEP, line):  # what a player reads during the longest silent part, and when
            print(f"  {time.monotonic() - begin:6.1f} s  {line.rstrip()}", flush=True)
        if not reached and re.search(until, line):
            reached = True
            end()
    process.wait()
    watch.cancel()
    log.write_text("\n".join(said), encoding="utf-8")
    return "\n".join(said), reached


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--over", type=Path, nargs="*", default=[])
    parser.add_argument("--work", type=Path)
    parser.add_argument("--needs-compiler", action="store_true")
    parser.add_argument("--disc-only", type=Path, help="only write the made-up disc")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.disc_only:
        return disc(args.disc_only)
    # Letters of several languages and brackets: no code page of Windows has all the letters, and CMake reads brackets as a pattern.
    work = args.work or Path(tempfile.mkdtemp(prefix="finished exe [2] José Ł Ж "))
    work.mkdir(parents=True, exist_ok=True)
    logs, image, faults = work / "logs", work / "made-up disc.iso", []
    logs.mkdir(exist_ok=True)
    disc(image)
    new = work / "new/TXRDriftRecomp-Windows-x64.exe"
    new.parent.mkdir(exist_ok=True)
    shutil.copyfile(args.exe, new)
    with open(f"{new}:Zone.Identifier", "w") as mark:
        mark.write("[ZoneTransfer]\nZoneId=3\n")

    def check(name, exe, arguments, tools, launcher=True, until=COMPILER, old=False):
        said, reached = run(exe, arguments, until, launcher, logs / f"{name}.log")
        fetched = re.findall(r"^Restoring (\S+)", said, re.M)
        refused = not args.needs_compiler and only_busybox_refused(said, tools)
        good = "network location" not in said and (reached or refused)
        result = "the compiler works" if reached else "all tools but BusyBox, whose site does not serve this machine" if refused else "STOPPED: " + " / ".join(said.splitlines()[-4:])[:600]
        print(f"{'ok   ' if good or old else 'WRONG'} {name}: {result}; tools not there before: {', '.join(fetched) or 'none'}", flush=True)
        if not good and not old:
            faults.append(name)

    def prepare(data):
        return ["--prepare", "--disc", image, "--data-dir", data, "--setup-dir", data / "cache/setup"]
    first = work / "from the launcher/recompdata"
    check("marked, --prepare", new, prepare(first), first / "cache/setup/portable")
    beside = new.parent / "TXRDriftRecompData/cache/setup"
    if not beside.exists() and (first / "cache/setup/portable").exists():
        shutil.copytree(first / "cache/setup/portable", beside / "portable")  # not 300 MB once more
    check("marked, double-click with a chosen disc", new, ["--disc", image], beside / "portable", launcher=False)
    for exe in args.over:
        name = exe.parent.name or exe.stem
        for how, until in (("half of its tools", r"^\[3/6\]|Restoring ninja|\(ninja\)"), ("up to its compiler", COMPILER)):
            data = work / f"over {name}, {how}/recompdata"
            check(f"{name}, {how}", exe.resolve(), prepare(data), data / "cache/setup/portable", until=until, old=True)
            check(f"over {name}, {how}", new, prepare(data), data / "cache/setup/portable")
    print(f"logs: {logs}")
    if faults:
        sys.exit("Failed: " + ", ".join(faults))


if __name__ == "__main__":
    main()
