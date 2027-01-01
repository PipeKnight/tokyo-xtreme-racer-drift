"""Warm local TXRD opening caches without touching player saves."""
import argparse
import filecmp
import os
import re
import signal
import shutil
import time
from contextlib import contextmanager
import subprocess
import sys
import tempfile
from pathlib import Path


PICTURE_EVERY = 100


def retry_busy(operation):
    """Allow Windows to release an image mapping after the runner exits."""
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6):
        try:
            return operation()
        except OSError as exc:
            if not isinstance(exc, PermissionError) and getattr(exc, "winerror", None) not in (32, 33):
                raise
            time.sleep(pause)
    return operation()


def publish(source, target):
    # A mapped DLL can be readable while a rename still fails on Windows.
    # Do not expose a half-written library to a parallel player.
    if target.is_file() and retry_busy(lambda: filecmp.cmp(source, target, shallow=False)):
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as handle:
        pending = Path(handle.name)
    try:
        retry_busy(lambda: shutil.copyfile(source, pending))
        retry_busy(lambda: pending.replace(target))
    finally:
        if pending.exists():
            retry_busy(pending.unlink)


@contextmanager
def scratch(cache):
    folder = Path(tempfile.mkdtemp(prefix="warmup-", dir=cache))
    try:
        yield str(folder)
    finally:
        # Preserve the real failure if cleanup also fails.
        try:
            retry_busy(lambda: shutil.rmtree(folder))
        except OSError as exc:
            print(f"Temporary folder cleanup deferred ({folder.name}): {exc}", file=sys.stderr)


def build_counts(work):
    # The first EE module can spend minutes compiling before any DLL exists.
    # Only count completed objects. Temporary output may appear on every retry.
    ready = objects = 0
    for kind in ("ee", "vu"):
        folder = work / kind
        ready += sum(1 for _ in folder.glob("????????-*"))
        for _, _, names in os.walk(folder):
            objects += sum(name.endswith((".o", ".obj")) for name in names)
    return ready, objects


def pictures_drawn(work):
    # A long way through the game compiles nothing and logs nothing. Its pictures show that it still runs.
    # Only the newest one stays: they are large.
    pictures = sorted((work / "pictures").glob("frame_*.ppm"), key=lambda file: (len(file.name), file.name))
    for old in pictures[:-1]:
        try:
            old.unlink()
        except OSError:
            pass  # still open on Windows, gone with the folder
    return int(re.sub(r"\D", "", pictures[-1].stem) or 0) if pictures else 0


def step(drawn, limit, made, seconds):
    """What the player reads meanwhile. The last programs are still compiled after the last picture."""
    drawn = min(drawn, limit)
    doing = f"Playing the start of the game unseen, picture {drawn} of {limit}" if drawn + PICTURE_EVERY <= limit else "Compiling the last programs"
    return 0.90 + 0.08 * drawn / limit, f"{doing}, {made} files compiled, {seconds} s"


def run_bounded(command, work, env, log, progress=False):
    windows = os.name == "nt"
    with log.open("wb") as output, subprocess.Popen(
        command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=output,
        stderr=subprocess.STDOUT, start_new_session=not windows,
        creationflags=subprocess.CREATE_NO_WINDOW if windows else 0,
    ) as process:
        start = time.monotonic()
        # Bound both stalls and total runtime. A slow but productive compiler
        # can exceed eight minutes on the first run, especially while linking.
        last_change = start
        previous = None
        # A PC that needs more than four minutes for a fifth of the way cannot finish it in twenty.
        limit = int(command[command.index("--frames") + 1])
        fifth = max(1, limit // 5)
        made = 0
        while True:
            try:
                status = process.wait(timeout=20)
                break
            except subprocess.TimeoutExpired:
                now = time.monotonic()
                ready, objects = build_counts(work)
                drawn = pictures_drawn(work)
                state = (os.fstat(output.fileno()).st_size, ready, objects, drawn // fifth)
                if state != previous:
                    previous, last_change = state, now
                crashed = b"[crash] the program crashed:" in log.read_bytes()
                if not crashed and now - start < 1200 and now - last_change < 240:
                    made = max(made, ready + objects)  # the object files of a finished library are deleted
                    part, text = step(drawn, limit, made, int(now - start))
                    print(f"progress {part:.2f} {text}" if progress else text, flush=True)
                    continue
                if windows:
                    try:
                        subprocess.run(
                            [str(Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"),
                             "/PID", str(process.pid), "/T", "/F"],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW, check=False, timeout=15,
                        )
                    finally:
                        if process.poll() is None:
                            process.kill()
                else:
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                raise subprocess.TimeoutExpired(command[0], int(now-start)) from None
        if status:
            raise subprocess.CalledProcessError(status, command[0])


def still_loads(args, cache, files):
    """Whether this runner takes the prepared libraries. A runner removes what a version with other generated code made, so it gets copies."""
    stamp = args.runner.stat()
    checked = f"{args.runner} {stamp.st_size} {stamp.st_mtime_ns}\n"
    note = cache / ".easy-setup-loads"
    try:
        if note.read_text(encoding="utf-8") == checked:
            return True
    except (OSError, UnicodeError):
        pass
    with scratch(cache) as directory:
        work = Path(directory)
        for kind in ("ee", "vu"):
            (work / kind).mkdir()
        for file in files:
            shutil.copyfile(cache / file, work / file)
        env = {name: value for name, value in os.environ.items() if not name.upper().startswith(("PS2_", "SDL_"))}
        env.update(PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"), PS2_EE_CXX=str(args.compiler), PS2_VU_CXX=str(args.compiler),
                   PS2_GS="soft", PS2_THREADS="0", TEMP=directory, TMP=directory, TMPDIR=directory)
        command = [str(args.runner), "--disc", str(args.disc), "--game-dir", directory, "--no-record",
                   "--memcard", str(work / "temporary.ps2"), "--frames", "2"]
        if getattr(args, "program", None):
            command.insert(1, str(args.program))
        try:
            subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        except (OSError, subprocess.SubprocessError):
            return True  # No answer. The game itself tells more than this check could.
        if not all((work / file).is_file() for file in files):
            return False
    note.write_text(checked, encoding="utf-8")
    return True


def warm(args):
    if (args.serial, args.version) != ("SLUS-21236", "1.00"):
        return

    cache = args.cache
    marker = cache / f".easy-setup-txrd-category-v2-{args.version}"
    recovery = cache / ".prefer-vulkan"
    if marker.is_file():
        files = marker.read_text(encoding="ascii").splitlines()
        types = {file.partition("/")[0] for file in files}
        suffix = ".dll" if os.name == "nt" else ".so"
        if types == {"ee", "vu"} and all(
            any(f.startswith(kind + "/") and f.endswith(suffix) for f in files) for kind in types
        ) and all(
            re.fullmatch(r"(ee|vu)/[0-9a-f]{8}-[A-Za-z0-9_.-]+", file)
            and (cache / file).is_file()
            and (file.endswith(".mark") or (cache / file).stat().st_size > 0) for file in files
        ) and still_loads(args, cache, files):
            return
        # Do not advertise a partially rebuilt cache if a repair is interrupted.
        retry_busy(lambda: marker.unlink(missing_ok=True))

    # One attempt that failed or was cut off must not hold up every start of the game. Only a new setup or another runner tries again.
    stamp = args.runner.stat()
    attempt = f"{args.runner} {stamp.st_size} {stamp.st_mtime_ns}"
    tried = cache / ".opening-tried"
    if not args.progress and tried.is_file() and tried.read_text(encoding="utf-8", errors="replace") == attempt:
        print("The opening was not prepared completely last time. The game compiles the rest while it runs. A new setup tries again.", flush=True)
        return
    cache.mkdir(parents=True, exist_ok=True)
    tried.write_text(attempt, encoding="utf-8")

    if args.progress:
        print("progress 0.90 Preparing opening code caches", flush=True)
    else:
        print("Preparing the opening. The game window will open after setup. "
              "This may take several minutes.", flush=True)
    cache.mkdir(parents=True, exist_ok=True)
    log = cache / "easy-setup-warmup.log"
    with scratch(cache) as directory:
        work = Path(directory)
        (work / "pictures").mkdir()
        env = {name: value for name, value in os.environ.items()
               if not name.upper().startswith(("PS2_", "SDL_"))}
        # Match both play paths. A temporary override must not erase a saved recovery.
        requested = os.environ.get("PS2_GPU_BACKEND")
        if requested:
            env["PS2_GPU_BACKEND"] = requested
        elif recovery.is_file():
            env["PS2_GPU_BACKEND"] = "vulkan"
        env.update(
            PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"),
            PS2_EE_CXX=str(args.compiler), PS2_VU_CXX=str(args.compiler),
            PS2_EE_LIVE_BG="0", PS2_EE_LIVE_QUICK="off",
            PS2_EE_LIVE_REPEATED_INTERPRET="1",
            # Raising the clang++ wrapper later leaves existing clang workers at low priority.
            PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS="2",
            PS2_VU_LIVE_DRAIN="1",
            # Threaded headless runs call _Exit before the VU setup drain.
            PS2_LANGUAGE="1", PS2_THREADS="0", TEMP=directory, TMP=directory, TMPDIR=directory,
        )

        # Navigate with an empty profile in a disposable guest. All game data comes from the DVD.
        limit = 4700
        command = [str(args.runner), "--disc", str(args.disc), "--game-dir", directory,
                   "--no-record", "--memcard", str(work / "temporary.ps2"),
                   "--ntsc", "--frames", str(limit),
                   "--frames-dir", str(work / "pictures"), "--frame-every", str(PICTURE_EVERY)]
        # Opening movies use EE only. Category Challenge starts the showroom VU code.
        for press in ("500:start:15", "960:start:15", "1660:start:12", "2250:cross:12",
                      "2760:right:10", "3020:cross:12", "3430:cross:10", "3900:cross:10"):
            command.extend(("--press", press))
        suffix = ".dll" if os.name == "nt" else ".so"
        driver_fault = False
        try:
            run_bounded(command, work, env, log, args.progress)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
            # The runner logs the frame limit before waiting for its last VU batch.
            # Replay once with the same private compiler outputs but fresh game state.
            # Never promote files on a timeout or accept a crash as a successful run.
            if not log.is_file():
                raise
            output = log.read_text(encoding="utf-8", errors="replace")
            # A Windows display driver can fault before boot and hang on exit.
            # Discard that attempt entirely. Persist the preference only after the retry succeeds.
            # The NVIDIA driver can fault before the first adapter log line.
            # Respect both an explicit API and a previously saved recovery.
            automatic = os.name == "nt" and not env.get("PS2_GPU_BACKEND")
            early_failure = "[crash] game: not started yet" in output and "[gpu]" not in output
            driver_fault = (automatic and "[crash] at: nvwgf2umx.dll" in output
                            and ("on Direct3D 12" in output or early_failure))
            finished = ("[crash]" not in output
                        and f"stopped after {limit} frames" in output
                        and ("setup did not finish compiling" in output
                             or isinstance(error, subprocess.TimeoutExpired))
                        and all(any((work / kind).glob(f"????????-*{suffix}")) for kind in ("ee", "vu")))
            if not (driver_fault or finished):
                raise
            retry = work / "retry"
            retry.mkdir()
            command[command.index("--game-dir") + 1] = str(retry)
            command[command.index("--memcard") + 1] = str(retry / "temporary.ps2")
            shutil.copyfile(log, cache / "easy-setup-first-pass.log")
            shutil.rmtree(work / "pictures", ignore_errors=True)  # the second pass counts from the start again
            (work / "pictures").mkdir(exist_ok=True)
            prefix = "progress 0.90 " if args.progress else ""
            if driver_fault or (automatic and "on Direct3D 12" in output):
                env["PS2_GPU_BACKEND"] = "vulkan"
            if driver_fault:
                work = retry
                env.update(PS2_EE_LIVE=str(work / "ee"), PS2_VU_LIVE=str(work / "vu"))
                print(prefix + "Retrying cache preparation on Vulkan", flush=True)
            else:
                print(prefix + "Verifying compiled libraries after a slow final batch", flush=True)
            run_bounded(command, work, env, log, args.progress)
        libraries = {kind: sorted((work / kind).glob(f"????????-*{suffix}")) for kind in ("ee", "vu")}
        output = log.read_text(encoding="utf-8", errors="replace")
        if (not all(libraries.values())
                or any(not f.stat().st_size for batch in libraries.values() for f in batch)
                or "[crash]" in output
                or f"stopped after {limit} frames" not in output):
            raise OSError("The setup run did not finish the opening and produce both code caches.")

        written = []
        for kind, generated in libraries.items():
            destination = cache / kind
            destination.mkdir(exist_ok=True)
            # EE whole-window markers prevent another whole-window build for the same overlay.
            if kind == "ee":
                generated += sorted((work / kind).glob("????????-whole-*.mark"))
            for file in generated:
                target = destination / file.name
                publish(file, target)
                written.append(target.relative_to(cache).as_posix())
        if driver_fault and "on Vulkan" in output:
            preference = work / recovery.name
            preference.write_text("Recovered from the NVIDIA Direct3D 12 driver fault.\n", encoding="ascii")
            retry_busy(lambda: preference.replace(recovery))
        complete = work / marker.name
        complete.write_text("\n".join(written) + "\n", encoding="ascii")
        retry_busy(lambda: complete.replace(marker))
        tried.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("disc", "runner", "compiler", "cache"):
        parser.add_argument("--" + path, required=True, type=lambda value: Path(value).resolve())
    parser.add_argument("--serial", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--progress", action="store_true")
    try:
        warm(parser.parse_args())
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        print(f"TXRD warm-up did not finish. Live compilation remains available. {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
