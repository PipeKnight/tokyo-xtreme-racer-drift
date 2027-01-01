"""Launch the native Windows runner after Easy Setup has prepared the disc."""

import argparse
import hashlib
import os
import re
import statistics
import runpy
import struct
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path


BACKEND_REVISION = "157e1781de61c1b338986a8f6350024838c048f1"
RUNNER_REVISION = "txrd-30"
BACKEND_ARCHIVE = "4548f2b3354bb7cd10a42e93b1769ac4d21f69a1f22037f41a8b12a3c146dc4e"  # SHA-256 of the pinned sources
PATCHES = Path(__file__).resolve().parents[1] / "patches"
PREPARE_FIRST = "Run --prepare with this disc before using --direct."
INSPECTOR = Path(__file__).with_name("Inspect-Disc.py")


def ensure_pthread_runtime(compiler, runner):
    """Retry transient Windows file locks, including a concurrent first launch."""
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            return stage_pthread_runtime(compiler, runner)
        except OSError as error:
            if not isinstance(error, PermissionError) and getattr(error, "winerror", None) not in (32, 33):
                raise
            time.sleep(pause)
    stage_pthread_runtime(compiler, runner)


def stage_pthread_runtime(compiler, runner):
    """Repair a cached MinGW runner using its own pinned toolchain."""
    source = compiler.with_name('libwinpthread-1.dll')
    target = runner.with_name(source.name)
    if target.is_file() and target.stat().st_size:
        return
    if not source.is_file() or not source.stat().st_size:
        raise OSError('Missing libwinpthread-1.dll in the LLVM-MinGW toolchain. '
                      'Restore the setup tools and run --prepare again.')
    # Keep partially written DLLs out of the loader search path.
    with tempfile.TemporaryDirectory(dir=runner.parent) as tmp:
        staged = Path(tmp) / source.name
        shutil.copyfile(source, staged)
        staged.replace(target)


def backend_name():
    """The folder of the patched sources, named as Get-BackendName in Backend.ps1 does it."""
    lines = [BACKEND_ARCHIVE + "\n"]
    for patch in sorted(PATCHES.glob("*.patch"), key=lambda path: path.name):
        lines.append(f"{hashlib.sha256(patch.read_bytes()).hexdigest()}  {patch.name}\n")
    return "backend-" + hashlib.sha256("".join(lines).encode()).hexdigest()[:12]


def identify(backend, disc, language):
    sys.path.insert(0, str(backend / "scripts"))
    from disc import Image

    inspector = runpy.run_path(str(INSPECTOR))
    image = Image(disc)
    with image.file:
        identity, elf = inspector["inspect"](image)
    return identity, inspector["runner_slot"](backend, identity, elf)


def report_video(log_path, requested):
    """Emit only known fields to launchers that collect console output."""
    # Do not forward arbitrary log lines, arguments, file paths or environment values.
    fields = {}
    if requested in ("1", "2", "3", "4", "6", "8", "auto", "low-spec", "low-spec-single"):
        fields["requested-scale"] = requested
    patterns = (
        ("window", rb"\[video\] requested [0-9]+x[0-9]+, SDL ([0-9]{1,5}x[0-9]{1,5}), .*"),
        ("viewport", rb"\[video\] surface [0-9]+x[0-9]+, viewport ([0-9.]{3,10}x[0-9.]{3,10}) at [0-9.,-]+, aspect (4:3|16:9|wide-camera)"),
        ("render", rb"\[video\] render ([1-468]x) ([0-9]{1,5}x[0-9]{1,5})"),
        ("api", rb"\[gpu\] graphics API: (Vulkan|Direct3D 12|D3D12|DX12|Metal|OpenGL)(?: .*)?"),
        ("auto-start", rb"\[video\] Auto scale starts at (2x)"),
        ("observed-switch", rb"\[gpu\] resolution scale switched to ([1-468]x)"),
        ("queue-error", rb"\[queue\] Startup (failed)\. Free some memory and restart the game\."),
        ("audio-dry", rb"\[audio\] the device got .*? the queue ran dry ([0-9]{1,9}) times? .*"),
    )
    try:
        # Keep post-run I/O bounded even for long sessions and verbose diagnostics.
        with log_path.open("rb") as stream:
            first = stream.read(65536)
            if len(first) == 65536:
                size = stream.seek(0, 2)
                stream.seek(max(65536, size - 65536))
                if size > 131072:
                    first = first.rpartition(b"\n")[0] + b"\n"
                    stream.seek(-1, 1)
                    if stream.read(1) != b"\n":
                        stream.readline(65536)
                first += stream.read(65536)
    except OSError:
        return
    # Restrict the summary to one observed resolution per scale.
    # Each entry describes sampled display updates, independent of animation FPS.
    cadence = {}
    for line in first.splitlines():
        if not line.startswith((b"[video]", b"[gpu]", b"[audio]", b"[queue]", b"[present]", b"[hitch]")) or len(line) > 512:
            continue
        # Report sampled stalls separately from cadence. A single multi-second
        # wait can disappear in a median. Never forward arbitrary status text.
        if line.startswith(b"[hitch]"):
            # Optional PS2_HITCH_LOG peaks can come from different frames.
            # Do not attribute an entire wait to the GPU or add the peaks.
            for keys, pattern in (
                (("poll",), rb"\[hitch\] SDL_PollEvent took ([0-9]{1,9}\.[0-9]) ms "
                            rb"\(it returned (?:nothing|an event), event type 0x[0-9a-f]{1,8}\)"),
                (("surface", "submit", "present"),
                 rb"\[hitch\] hand-over of a picture took [0-9]{1,9}\.[0-9] ms: flush [0-9]{1,9}\.[0-9], "
                 rb"waiting for the next screen picture ([0-9]{1,9}\.[0-9]), "
                 rb"submit ([0-9]{1,9}\.[0-9]), present ([0-9]{1,9}\.[0-9])"),
                (("frame",), rb"\[hitch\] frame [0-9]+ took ([0-9]{1,9}\.[0-9]) ms: waited for the window "
                             rb"thread [0-9]+\.[0-9] ms, for the sound [0-9]+\.[0-9] ms; the emulation thread "
                             rb"itself used [0-9]+\.[0-9] ms of CPU; sound queued [0-9]+ ms"),
            ):
                match = re.fullmatch(pattern, line)
                if match:
                    for part, raw in zip(keys, match.groups()):
                        key = f"sampled-{part}-ms"
                        if float(raw) >= 50 and float(raw) > float(fields.get(key, 0)):
                            fields[key] = raw.decode("ascii")
                    break
            continue
        if line.startswith(b"[present]"):
            stall = re.fullmatch(
                rb"\[present\] (?:getting the next screen picture: status [A-Za-z0-9_]+ after "
                rb"([0-9]{1,9}) ms \(problem [0-9]+\)|submitting and presenting a picture took "
                rb"([0-9]{1,9}) ms \(slow [0-9]+\))", line)
            if stall:
                key = "sampled-acquire-ms" if stall[1] else "sampled-submit-present-ms"
                delay = int(stall[1] or stall[2])
                if delay >= 100 and delay > int(fields.get(key, 0)):
                    fields[key] = str(delay)
            continue
        if line.startswith(b"[audio] the device got "):
            silence = re.search(rb"\(about ([0-9]{1,7}\.[0-9]{2}) s of silence in between\)", line)
            if silence and silence[1] != b"0.00":
                fields["audio-gap-total-s"] = silence[1].decode("ascii")
        if line.startswith(b"[audio] stretching:"):
            # A dry queue and a tempo correction are different symptoms.
            timing = re.fullmatch(
                rb"\[audio\] stretching: [0-9]{1,7}\.[0-9]{2} s of game sound played as "
                rb"[0-9]{1,7}\.[0-9]{2} s, ([0-9]{1,7}\.[0-9]{2}) s of that stretched "
                rb"\(slowest tempo x[0-9]{1,2}\.[0-9]{2}; ([0-9]{1,7}\.[0-9]{2}) s at the "
                rb"limit of x[0-9]{1,2}\.[0-9], where it runs dry like without stretching\)", line)
            if timing:
                for key, value in zip(("audio-stretched-s", "audio-limit-s"), timing.groups()):
                    if value != b"0.00":
                        fields[key] = value.decode("ascii")
            continue
        rate = re.fullmatch(
            rb"\[video\] cadence (50|60)Hz ([1-468]x) ([1-9][0-9]{0,4}x[1-9][0-9]{0,4}) ([0-9]{1,3}\.[0-9])", line)
        if rate:
            hz, scale, size, observed = (item.decode("ascii") for item in rate.groups())
            if scale not in cadence or cadence[scale][:2] != (hz, size):
                cadence[scale] = (hz, size, [])
            cadence[scale][2].append(float(observed))
            continue
        for key, pattern in patterns:
            match = re.fullmatch(pattern, line)
            if match:
                fields[key] = "/".join(item.decode("ascii") for item in match.groups())
                break
    for scale, (hz, size, samples) in sorted(cadence.items()):
        median = statistics.median(samples)
        fields[f"refresh-{scale}"] = f"{size}/{median:.1f}of{hz}Hz/n={len(samples)}"
        # Lowest sampled interval, not a frame-time percentile.
        if min(samples) < 0.85 * int(hz):
            fields[f"sampled-low-{scale}"] = f"{min(samples):.1f}"
    if fields:
        try:
            print("[report] " + " ".join(f"{key}={value}" for key, value in fields.items()), flush=True)
        except OSError:
            pass  # A closed launcher console must not change the runner status.


def refuse_second_start(card):
    """The running game holds a lock beside its memory card. A second game would get no card and could not save."""
    try:
        with open(f"{card}.lock", "r+b"):  # a file that a crash left behind can be opened
            pass
    except FileNotFoundError:
        pass
    except PermissionError:
        raise OSError("The game is already running. Close it before you start it again.") from None


def launch(args, disc, backend, identity, slot):
    runner_dir = backend / "build" / f"native-{slot}"
    runner = runner_dir / "ps2run.exe"
    ready = runner_dir / ".txrd-ready"
    compiler = (args.ToolsDirectory or args.SetupDirectory / "portable") / "llvm-mingw" / "bin" / "clang++.exe"
    if not all(path.is_file() for path in (runner, ready, runner_dir / "SDL2.dll", compiler)):
        raise OSError(PREPARE_FIRST)
    if ready.read_text(encoding="utf-8") != RUNNER_REVISION:
        raise OSError(PREPARE_FIRST)

    ensure_pthread_runtime(compiler, runner)

    player = args.DataDirectory
    logs = player / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    temp = args.SetupDirectory / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    cache = player / "cache" / BACKEND_REVISION / slot
    allowed = {"PS2_GS", "PS2_GPU_BACKEND", "PS2_EE_LIVE_BG", "PS2_LANGUAGE", "PS2_SCALE", "PS2_ROAD_AF", "PS2_MIP_FILTER",
               "PS2_INTERP_RANGE", "PS2_DISC_BESIDE", "PS2_FIELD_LINES", "PS2_FIELD_MOTION", "PS2_TILE_THREAD", "PS2_GPU_SUBMIT_THREAD", "PS2_GPU_LOW_POWER",
               "PS2_PAD_PROFILE", "PS2_WHEEL_FFB", "PS2_WHEEL_FFB_INVERT", "PS2_VU_LIVE_PRIORITY",
               "PS2_VU_LIVE_JOBS", "PS2_GS_NATIVE32", "PS2_GS_NATIVE_TRIANGLES",
               "PS2_GS_DECODE_SPRITE", "PS2_GS_TILE_BOUNDS"}
    env = {k: v for k, v in os.environ.items() if not k.startswith("PS2_") or k in allowed}
    if not env.get("PS2_GPU_BACKEND") and (cache / ".prefer-vulkan").is_file():
        env["PS2_GPU_BACKEND"] = "vulkan"
    if args.Headless:
        env.setdefault("PS2_VU_LIVE_PRIORITY", "normal")
        env.setdefault("PS2_VU_LIVE_JOBS", "2")
    elif args.VSync != "auto":
        env["PS2_PRESENT_MODE"] = "fifo" if args.VSync == "on" else "immediate"
    env.update(TEMP=str(temp), TMP=str(temp), PS2_EE_LIVE=str(cache / "ee"),
               PS2_VU_LIVE=str(cache / "vu"), PS2_VU_CXX=str(compiler),
               PS2_EE_CXX=str(compiler), PS2_EE_LIVE_REPEATED_INTERPRET="1")
    if not env.get("PS2_LANGUAGE"):
        env["PS2_LANGUAGE"] = "1"
    presentation = getattr(args, "Presentation", None)
    if not args.Headless and presentation == "sdl":
        env["PS2_SDL_RENDERER"] = "1"
    elif presentation == "standard":
        env.pop("PS2_SDL_RENDERER", None)
    if args.RenderScale in ("low-spec", "low-spec-single"):
        if args.RenderScale == "low-spec-single" and not args.Headless:
            env["PS2_ONE_THREAD"] = "1"
        env.update(PS2_AUTO_SCALE="0", PS2_SCALE="1", PS2_HW_CHECK_THREADS="0", PS2_NO_VU_THREAD="1",
                   PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1")
        if not (args.WindowSize or args.Fullscreen or args.Headless):
            env["PS2_WINDOW_SIZE"] = "640x480"
    elif args.RenderScale:
        env["PS2_AUTO_SCALE"] = "1" if args.RenderScale == "auto" else "0"
        env["PS2_SCALE"] = "2" if args.RenderScale == "auto" else args.RenderScale
    if args.ControllerLayout:
        env["PS2_PAD_PROFILE"] = args.ControllerLayout
    # button layouts of controllers that SDL does not know
    env.setdefault("PS2_PAD_LIST", str(Path(__file__).resolve().parents[1] / "third_party/gamecontrollerdb/gamecontrollerdb.txt"))
    # The game draws every second field half a line lower. The window shows both where they belong and mixes them only where the picture stands still. 0 switches it off.
    if not args.Headless:
        env.setdefault("PS2_FIELD_LINES", "1")
        env.setdefault("PS2_FIELD_MOTION", "1")
    # this game does not pause by itself when its controller is lost, so it sees no empty port and need not set the controller up again
    env.setdefault("PS2_PAD_EMPTY", "0")
    if not args.Headless and presentation == "sdl" and getattr(args, "VSync", "auto") != "auto":
        env["SDL_RENDER_VSYNC"] = "1" if args.VSync == "on" else "0"
    if not args.Headless and args.RenderScale in ("3", "4", "6", "8"):
        env.setdefault("PS2_TILE_THREAD", "1")
        env.setdefault("PS2_GPU_SUBMIT_THREAD", "1")
    if getattr(args, "RoadFilter", None):
        env["PS2_ROAD_AF"] = "0" if args.RoadFilter == "off" else args.RoadFilter
    if getattr(args, "MipFilter", None):
        env["PS2_MIP_FILTER"] = args.MipFilter
    if args.WindowSize:
        env["PS2_WINDOW_SIZE"] = args.WindowSize

    command = [str(runner), "--disc", disc.as_posix(), "--game-dir", str(player), "--no-record",
               "--pal" if identity["video"] == "PAL" else "--ntsc"]
    if not args.Headless:
        command.append("--window")
    if args.Fullscreen:
        # Keep the desktop surface in physical pixels on scaled Windows displays.
        env.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
        command.append("--fullscreen")
    if getattr(args, "WideCamera", False):
        env["PS2_WIDE_CAMERA"] = "1"
    if args.Widescreen or getattr(args, "WideCamera", False):
        command.append("--widescreen")
    if not args.NoSave:
        card = player / f"txrd-{identity['serial'].lower()}.ps2"
        refuse_second_start(card)
        command.extend(("--memcard", str(card)))
    if args.FrameLimit:
        command.extend(("--frames", str(args.FrameLimit)))

    (player / "disc.txt").write_text(str(disc), encoding="utf-8")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    stderr_path = logs / f"runner-{stamp}.stderr.log"
    print(f"Tokyo Xtreme Racer Drift {identity['serial']} {identity['version']} ({identity['video']})")
    print(f"Runner log: logs/{stderr_path.name}", flush=True)
    with stderr_path.open("wb") as errors, (logs / f"runner-{stamp}.stdout.log").open("wb") as output:
        status = subprocess.run(command, cwd=player, env=env, stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=False).returncode
    report_video(stderr_path, args.RenderScale)
    if not status and args.FrameLimit:
        with stderr_path.open("rb") as log:
            if not any(f"stopped after {args.FrameLimit} frames".encode() in line and b"frame limit reached" in line for line in log):
                print(f"Capture ended prematurely. See {stderr_path}.", file=sys.stderr)
                return 3
    if status:
        print(f"The runner stopped with exit code {status}. See {stderr_path}.", file=sys.stderr)
        return 3
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("Disc", "DataDirectory", "SetupDirectory"):
        parser.add_argument(f"-{path}", required=True, type=Path)
    for flag in ("Fullscreen", "Widescreen", "WideCamera", "Headless", "NoSave"):
        parser.add_argument(f"-{flag}", action="store_true")
    parser.add_argument("-VSync", type=str.lower, choices=("auto", "on", "off"), default="auto")
    parser.add_argument("-ToolsDirectory", type=Path)
    parser.add_argument("-WindowSize")
    parser.set_defaults(DiscLanguage="english")
    parser.add_argument("-Presentation", type=str.lower, choices=("standard", "sdl"))
    parser.add_argument("-RoadFilter", choices=("off", "2", "4"))
    parser.add_argument("-MipFilter", choices=("guest", "base", "blend"))
    parser.add_argument("-RenderScale", choices=("1", "2", "3", "4", "6", "8", "auto", "low-spec", "low-spec-single"))
    parser.add_argument("-ControllerLayout", choices=("classic", "racing-triggers", "wheel"))
    parser.add_argument("-FrameLimit", type=int, default=0)
    args = parser.parse_args()
    if args.WindowSize:
        args.WindowSize = args.WindowSize.lower()
        if not re.fullmatch(r"[0-9]{3,4}x[0-9]{3,4}", args.WindowSize):
            parser.error("Use a window size such as 1920x1080.")
        width, height = map(int, args.WindowSize.split("x"))
        if not (320 <= width <= 7680 and 240 <= height <= 4320):
            parser.error("Use a width of 320 to 7680 and a height of 240 to 4320.")
    if not 0 <= args.FrameLimit <= 100000:
        parser.error("Frame limit must be between 0 and 100000.")

    backend = args.SetupDirectory / backend_name()
    disc = args.Disc.resolve()
    if not backend.is_dir():
        parser.exit(3, PREPARE_FIRST + "\n")
    try:
        identity, slot = identify(backend, disc, args.DiscLanguage)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(2, f"TXRDrift disc inspection failed. {error}\n")
    try:
        return launch(args, disc, backend, identity, slot)
    except OSError as error:
        parser.exit(3, f"Windows direct launch failed. {error}\n")


if __name__ == "__main__":
    # Setup and direct play must work with the same private DLLs.
    if len(sys.argv) == 4 and sys.argv[1] == "--stage-runtime":
        try:
            ensure_pthread_runtime(Path(sys.argv[2]), Path(sys.argv[3]))
        except OSError as error:
            sys.exit(f"Windows runtime setup failed. {error}")
        sys.exit(0)
    sys.exit(main())
