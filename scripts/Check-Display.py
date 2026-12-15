"""Verify the Windows launcher's actual SDL window and the WebGPU game rectangle."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile


def verify(text, size, wide, fullscreen, frames):
    if f"stopped after {frames} frames" not in text or "frame limit reached" not in text:
        raise ValueError("The timed launch did not finish")
    window = re.search(r"^\[video\] requested (\d+x\d+), SDL (\d+x\d+), (.+)$", text, re.M)
    if not window:
        raise ValueError("No window size reported. Run Prepare with the current launcher.")
    expected = size or ("1280x720" if wide else "960x720")
    if window[1] != expected or window[3] != ("desktop fullscreen" if fullscreen else "windowed"):
        raise ValueError(f"Launcher requested the wrong mode: {window[0]}")
    if not fullscreen and window[2] != expected:
        raise ValueError(f"Expected {expected}, got {window[2]} from SDL")
    reports = re.findall(r"^\[video\] surface (\d+)x(\d+), viewport ([\d.]+)x([\d.]+) "
                         r"at (-?[\d.]+),(-?[\d.]+), aspect (4:3|16:9)$", text, re.M)
    if not reports:
        raise ValueError("No GPU viewport submitted")
    for report in reports:
        w, h, vw, vh, x, y = map(float, report[:6])
        if min(w, h, vw, vh) <= 0 or report[6] != ("16:9" if wide else "4:3"):
            raise ValueError(f"Invalid surface or guest aspect: {report}")
        ratio = 16 / 9 if wide else 4 / 3
        width = min(w, ratio * h)
        height = width / ratio
        target = (width, height, (w - width) / 2, (h - height) / 2)
        if any(abs(a - b) > 0.02 for a, b in zip((vw, vh, x, y), target)):
            raise ValueError(f"Stretched, cropped or uncentered picture: {report}")
    if not fullscreen and f"{int(w)}x{int(h)}" != window[2]:
        raise ValueError(f"Check DPI scaling: window {window[2]}, surface {w:g}x{h:g}")
    return f"{window[3]} {window[2]}, surface {w:g}x{h:g}, viewport {vw:g}x{vh:g} at {x:g},{y:g}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("disc", type=Path)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--tools-dir", type=Path)
    parser.add_argument("--fullscreen", action="store_true", help="Also test desktop fullscreen")
    parser.add_argument("--quick", action="store_true", help="Only run two ultrawide checks")
    args = parser.parse_args()
    modes = [("3440x1440", False, False, 1), ("3440x1440", True, False, 2)]
    if not args.quick:
        modes.extend([(None, False, False, 1), ("640x480", False, False, 1),
                      ("2560x1440", False, False, 2), ("3840x2160", True, False, 1),
                      ("5120x1440", True, False, 1)])
    if args.fullscreen:
        modes.append((None, False, True, 1))
    root = Path(__file__).resolve().parents[1] / "local"
    root.mkdir(exist_ok=True)
    data = Path(tempfile.mkdtemp(prefix="display-", dir=root))
    print(f"Test folder: {data}", flush=True)
    frames = 180
    for i, (size, wide, full, scale) in enumerate(modes):
        profile = data / f"case-{i}"
        command = [args.exe.resolve(), "--disc", args.disc.resolve(), "--setup-dir", args.setup.resolve(),
                   "--data-dir", profile, "--direct", "--no-save", "--frame-limit", str(frames),
                   "--render-scale", str(scale), "--fullscreen" if full else "--windowed"]
        if args.tools_dir:
            command.extend(["--tools-dir", args.tools_dir.resolve()])
        if size:
            command.extend(["--window-size", size])
        if wide:
            command.append("--widescreen")
        with (data / f"case-{i}.log").open("xb") as log:
            subprocess.run(command, cwd=data, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
        path, = (profile / "logs").glob("runner-*.stderr.log")
        print(verify(path.read_text(errors="replace"), size, wide, full, frames), flush=True)
        if any(profile.rglob("*.ps2")):
            raise RuntimeError("Display check unexpectedly created a memory card")


if __name__ == "__main__":
    main()
