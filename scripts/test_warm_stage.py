import contextlib
import importlib.util
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("stage", Path(__file__).with_name("Warm-Stage.py"))
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class StageTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"PS2_GPU_BACKEND": ""})
        env.start()
        self.addCleanup(env.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.args = SimpleNamespace(cache=self.root, serial="SLUS-21236", version="1.00",
                                    compiler="cc", disc="disc", runner=Path(__file__), progress=True)

    def simulate(self, command, work, env, log, progress):
        self.assertEqual(env["PS2_THREADS"], "0")
        self.assertEqual(env["PS2_VU_LIVE_DRAIN"], "1")
        self.assertEqual(env["PS2_VU_LIVE_PRIORITY"], "normal")
        self.assertEqual(env["PS2_VU_LIVE_JOBS"], "2")
        for kind in ("ee", "vu"):
            (work / kind).mkdir()
            (work / kind / ("12345678-unit" + (".dll" if os.name == "nt" else ".so"))).write_bytes(b"exe")
        (work / "ee/12345678-whole-unit.mark").touch()
        log.write_text("[boot] Opening\nstopped after 4700 frames\n")

    def test_interrupted_repair_invalidates_marker_and_preserves_card(self):
        card = self.root / "player.ps2"
        card.write_bytes(b"untouched")
        with patch.object(stage, "run_bounded", side_effect=self.simulate):
            stage.warm(self.args)
        marker, = self.root.glob(".easy-setup-*")
        next((self.root / "vu").glob("*-unit.*")).unlink()

        def interrupt(command, work, env, log, progress):
            self.assertNotEqual(command[command.index("--memcard") + 1], str(card))
            log.write_text("stopped by test before the frame limit\n")
            raise subprocess.TimeoutExpired("runner", 1)

        with patch.object(stage, "run_bounded", side_effect=interrupt):
            with self.assertRaises(subprocess.TimeoutExpired):
                stage.warm(self.args)
        self.assertFalse(marker.exists())
        self.assertEqual(card.read_bytes(), b"untouched")
        with patch.object(stage, "run_bounded", side_effect=self.simulate) as runner:
            stage.warm(self.args)
            stage.warm(self.args)
            self.assertEqual(runner.call_count, 1)
        self.assertTrue(marker.exists())

    def test_repair_keeps_recovered_backend_and_respects_override(self):
        preference = self.root / ".prefer-vulkan"
        preference.write_text("known good")
        for choice, expected in (("", "vulkan"), ("d3d12", "d3d12"), ("", "vulkan")):
            with self.subTest(choice=choice), patch.dict(os.environ, {"PS2_GPU_BACKEND": choice}):
                for library in (self.root / "vu").glob("*-unit.*"):
                    library.unlink()
                with patch.object(stage, "run_bounded", side_effect=self.simulate) as runner:
                    stage.warm(self.args)
                self.assertEqual(runner.call_args.args[2].get("PS2_GPU_BACKEND"), expected)
                self.assertEqual(preference.read_text(), "known good")

    def test_explicit_driver_choice_is_not_silently_overridden(self):
        def crash(command, work, env, log, progress):
            log.write_text("[gpu] NVIDIA on Direct3D 12\n[crash] at: nvwgf2umx.dll+0x80EC56\n")
            raise subprocess.CalledProcessError(1, "runner")

        with patch.dict(os.environ, {"PS2_GPU_BACKEND": "d3d12"}), \
                patch.object(stage, "run_bounded", side_effect=crash) as runner:
            with self.assertRaises(subprocess.CalledProcessError):
                stage.warm(self.args)
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(runner.call_args.args[2].get("PS2_GPU_BACKEND"), "d3d12")
        self.assertFalse((self.root / ".prefer-vulkan").exists())
        self.assertFalse(list(self.root.glob(".easy-setup-*")))

    def test_first_module_build_counts_as_progress_before_linking(self):
        src = self.root / "ee/work-1234/src"
        src.mkdir(parents=True)
        (src / "unit.o.tmp").touch()
        self.assertEqual(stage.build_counts(self.root), (0, 0))
        (src / "unit.o").touch()
        self.assertEqual(stage.build_counts(self.root), (0, 1))
        (src / "unit2.obj").touch()
        (self.root / "ee/12345678-unit.dll").touch()
        self.assertEqual(stage.build_counts(self.root), (1, 2))

    @unittest.skipUnless(os.name == "posix", "stops the game with a signal")
    def test_only_a_game_that_stands_still_is_stopped(self):
        # A minute passes with every look at the clock. The game says nothing in between.
        def run(draw, frames=30, pictures=300):
            work = self.root / "work"
            shutil.rmtree(work, ignore_errors=True)
            (work / "pictures").mkdir(parents=True)
            clock = iter(range(0, 100000, 60))
            looks = []

            def wait(process, timeout=None):
                if not timeout or len(looks) >= frames:
                    return 0
                looks.append(0)
                if draw(len(looks)):
                    (work / f"pictures/frame_{len(looks) * pictures:05d}.ppm").touch()
                raise subprocess.TimeoutExpired("runner", timeout)

            with patch.object(stage.subprocess.Popen, "wait", wait), patch.object(stage.time, "monotonic", lambda: next(clock)), \
                    patch.object(stage.os, "killpg", create=True) as kill, contextlib.redirect_stdout(io.StringIO()) as out:
                try:
                    stage.run_bounded(["true", "--frames", "3000"], work, dict(os.environ), self.root / "log", True)
                    return "finished", len(looks), out.getvalue(), sorted(p.name for p in (work / "pictures").iterdir())
                except subprocess.TimeoutExpired:
                    self.assertTrue(kill.called)
                    return "stopped", len(looks), out.getvalue(), None

        slow = run(lambda look: look % 3 == 0, 18)
        self.assertEqual(slow[:2], ("finished", 18))
        said = run(lambda look: True, 18)[2].splitlines()
        self.assertEqual(said[1], "progress 0.92 Playing the start of the game unseen, picture 600 of 3000, 0 files compiled, 120 s")
        self.assertEqual(said[-1], "progress 0.98 Compiling the last programs, 0 files compiled, 1080 s")
        shares = [line.split()[1] for line in said]
        self.assertEqual(shares, sorted(shares))
        self.assertEqual(len(slow[3]), 1)
        self.assertEqual(run(lambda look: False)[:2], ("stopped", 5))
        self.assertEqual(run(lambda look: True)[:2], ("stopped", 20))  # twenty minutes are the end in any case
        # 600 pictures are a fifth of the way: at 100 a minute it would take half an hour, at 200 a quarter
        self.assertEqual(run(lambda look: True, 15, 100)[:2], ("stopped", 5))
        self.assertEqual(run(lambda look: True, 15, 200)[:2], ("finished", 15))

    def test_slow_drain_replays_once_with_private_cache(self):
        def slow(command, work, env, log, progress):
            if (work / "retry").is_dir():
                self.assertEqual(command[command.index("--game-dir") + 1], str(work / "retry"))
                self.assertTrue(list((work / "vu").glob("12345678-unit.*")))
                self.assertFalse(list(self.root.glob(".easy-setup-*")))
                log.write_text("[boot] Opening\nstopped after 4700 frames\n")
                return
            self.simulate(command, work, env, log, progress)
            raise subprocess.TimeoutExpired("runner", 1202)

        with patch.object(stage, "run_bounded", side_effect=slow) as run:
            stage.warm(self.args)
            self.assertEqual(run.call_count, 2)
        self.assertTrue(list(self.root.glob(".easy-setup-*")))

    def test_failed_retry_keeps_cache_unpublished(self):
        def stuck(command, work, env, log, progress):
            if not (work / "retry").exists():
                self.simulate(command, work, env, log, progress)
            raise subprocess.TimeoutExpired("runner", 1202)

        with patch.object(stage, "run_bounded", side_effect=stuck) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                stage.warm(self.args)
            self.assertEqual(run.call_count, 2)
        self.assertFalse(list(self.root.glob(".easy-setup-*")))

    @unittest.skipUnless(os.name == "nt", "Windows graphics driver recovery")
    def test_driver_fault_uses_fresh_cache_on_vulkan(self):
        self._check_driver_retry("[gpu] NVIDIA on Direct3D 12\n[crash] at: nvwgf2umx.dll+0x80EC56\n")

    @unittest.skipUnless(os.name == "nt", "Windows graphics driver recovery")
    def test_driver_crash_before_first_adapter_log(self):
        self._check_driver_retry("[crash] at: nvwgf2umx.dll+0x80EC56\n[crash] game: not started yet\n")

    def test_no_retry_for_forced_backend_or_ambiguous_fault(self):
        early = "[crash] at: nvwgf2umx.dll+0x80EC56\n[crash] game: not started yet\n"
        def crash(command, work, env, log, progress):
            log.write_text(message)
            raise subprocess.CalledProcessError(1, "runner")
        for api, message in (("dx12", early), ("vulkan", early), ("", "[gpu] NVIDIA on Vulkan\n"+early),
                             ("", early.replace("nvwgf2umx", "other")), ("", early.splitlines()[0])):
            with self.subTest(api=api, message=message), patch.dict(os.environ, PS2_GPU_BACKEND=api):
                with patch.object(stage, "run_bounded", side_effect=crash) as run:
                    with self.assertRaises(subprocess.CalledProcessError):
                        stage.warm(self.args)
                    self.assertEqual(run.call_count, 1)
                    self.assertFalse((self.root / ".prefer-vulkan").exists())

    def _check_driver_retry(self, failure):
        def driver(command, work, env, log, progress):
            if work.name == "retry":
                self.assertEqual(env["PS2_GPU_BACKEND"], "vulkan")
                self.assertEqual(env["PS2_EE_LIVE"], str(work / "ee"))
                self.assertEqual(env["PS2_VU_LIVE"], str(work / "vu"))
                self.simulate(command, work, env, log, progress)
                with log.open("a") as out:
                    out.write("[gpu] NVIDIA on Vulkan\n")
                return
            (work / "ee").mkdir()
            (work / "ee/87654321-failed.dll").write_bytes(b"partial")
            log.write_text(failure)
            raise subprocess.CalledProcessError(1, "runner")

        with patch.object(stage, "run_bounded", side_effect=driver) as run:
            stage.warm(self.args)
            self.assertEqual(run.call_count, 2)
        self.assertTrue((self.root / ".prefer-vulkan").is_file())
        self.assertFalse((self.root / "ee/87654321-failed.dll").exists())
        self.assertTrue(list(self.root.glob(".easy-setup-*")))

    def test_programs_of_another_version_are_prepared_again(self):
        def runner(command, cwd, env, **options):
            # As the runner does: what it cannot use is removed, here from the copies.
            self.assertNotEqual(Path(env["PS2_VU_LIVE"]), self.root / "vu")
            self.assertEqual(env["PS2_GS"], "soft")
            if self.refused:
                next(Path(env["PS2_VU_LIVE"]).iterdir()).unlink()

        with patch.object(stage, "run_bounded", side_effect=self.simulate) as run, \
                patch.object(stage.subprocess, "run", side_effect=runner) as look:
            self.refused = False
            stage.warm(self.args)
            stage.warm(self.args)
            stage.warm(self.args)
            self.assertEqual((run.call_count, look.call_count), (1, 1))  # the same runner is asked once
            (self.root / ".easy-setup-loads").unlink()
            self.refused = True
            stage.warm(self.args)
            self.assertEqual((run.call_count, look.call_count), (2, 2))
            look.side_effect = subprocess.TimeoutExpired("runner", 1)
            stage.warm(self.args)
            self.assertEqual((run.call_count, look.call_count), (2, 3))

    def test_warm_and_repair_incomplete_cache(self):
        with patch.object(stage, "run_bounded", side_effect=self.simulate) as run:
            stage.warm(self.args)
            stage.warm(self.args)
            self.assertEqual(run.call_count, 1)
            library = next((self.root / "ee").glob("*-unit.*"))
            library.write_bytes(b"")
            stage.warm(self.args)
            self.assertEqual(library.read_bytes(), b"exe")
            self.assertEqual(run.call_count, 2)

    def test_locked_source_and_stale_target_of_equal_size(self):
        source, target = self.root / "a.dll", self.root / "b.dll"
        source.write_bytes(b"new")
        target.write_bytes(b"old")
        replace = Path.replace
        attempts = []
        def busy(path, destination):
            self.assertNotEqual(path, source)
            self.assertEqual(target.read_bytes(), b"old")
            attempts.append(path)
            if len(attempts) < 3:
                raise PermissionError("busy")
            return replace(path, destination)
        with patch.object(stage.time, "sleep"), patch.object(Path, "replace", busy):
            stage.publish(source, target)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(source.read_bytes(), target.read_bytes())
        self.assertFalse(list(self.root.glob("*.part")))

    def test_failed_publish_preserves_previous_dll(self):
        source, target = self.root / "a.dll", self.root / "b.dll"
        source.write_bytes(b"next")
        target.write_bytes(b"old")
        with patch.object(stage.time, "sleep"), patch.object(Path, "replace", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                stage.publish(source, target)
        self.assertEqual(target.read_bytes(), b"old")
        self.assertFalse(list(self.root.glob("*.part")))

    def test_cleanup_does_not_hide_primary_error(self):
        with patch.object(stage.time, "sleep"), patch.object(stage.shutil, "rmtree", side_effect=PermissionError()), \
                contextlib.redirect_stderr(io.StringIO()), \
                patch.object(stage, "run_bounded", side_effect=subprocess.TimeoutExpired("runner", 240)):
            with self.assertRaises(subprocess.TimeoutExpired):
                stage.warm(self.args)
        self.assertFalse(list(self.root.glob(".easy-setup-*")))


if __name__ == "__main__":
    unittest.main()
