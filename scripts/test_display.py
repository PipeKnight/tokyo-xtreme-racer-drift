"""Check both dimensions and aspect rather than trusting launch arguments."""
from pathlib import Path
import runpy
import unittest

verify = runpy.run_path(str(Path(__file__).with_name("Check-Display.py")))["verify"]
LOG = """[video] requested 3440x1440, SDL 3440x1440, windowed
[video] surface 3440x1440, viewport 1920.00x1440.00 at 760.00,0.00, aspect 4:3
[ee] stopped after 180 frames, 123 cycles: frame limit reached
"""


class DisplayTests(unittest.TestCase):
    def test_ultrawide(self):
        verify(LOG, "3440x1440", False, False, 180)
        wide = LOG.replace("4:3", "16:9").replace("1920", "2560").replace("760", "440")
        verify(wide, "3440x1440", True, False, 180)

    def test_regressions(self):
        for log in (LOG.replace("SDL 3440x1440", "SDL 960x720"), LOG.replace("1920", "3440"),
                    LOG.replace("760", "0"), LOG.replace("180 frames", "120 frames"),
                    LOG.replace("surface 3440", "surface 2560"), LOG.replace("4:3", "16:9")):
            with self.assertRaises(ValueError):
                verify(log, "3440x1440", False, False, 180)
