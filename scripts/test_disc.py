import io
import struct
import unittest
from test_runner_slot import disc


class Image:
    def __init__(self, serial):
        program = serial.replace("-", "_")
        self.program = program[:-2] + "." + program[-2:]
        self.file = io.BytesIO()
        self.entries = {}
        self.add("SYSTEM.CNF", f"BOOT2 = cdrom0:\\{self.program};1\r\nVER=1.07\r\n".encode())
        elf = bytearray(52)
        elf[:7] = b"\x7fELF\x01\x01\x01"
        struct.pack_into("<HH", elf, 16, 2, 8)
        self.add(self.program, elf)
        for archive in disc.ARCHIVES:
            self.add(archive, b"fixture")

    def add(self, name, data):
        sector = getattr(self, "size", 0) // 2048 + 1
        self.entries[name] = (name, None, sector, len(data))
        self.file.seek(sector * 2048)
        self.file.write(data)
        self.size = self.file.tell()

    def files(self):
        return list(self.entries.values())


class Identification(unittest.TestCase):

    def test_region_uses_disc_metadata(self):
        for serial, mode in (("SLUS-21236", "NTSC"), ("PBPX-95506", "PAL"), ("SLXX-99999", "PAL")):
            image = Image(serial)
            image.add("SYSTEM.CNF", f"BOOT2=cdrom0:\\{image.program};1\nVER=1.00\nVMODE={mode}\n".encode())
            identity, _ = disc.inspect(image)
            self.assertEqual((identity["serial"], identity["video"]), (serial, mode))

    def test_repack(self):
        image = Image("SLUS-21236")
        identity, elf = disc.inspect(image)
        image.add("EXTRA.DAT", b"optional")
        for entry in disc.ARCHIVES:
            image.add(entry, b"changed")
        self.assertEqual(disc.inspect(image), (identity, elf))

    def test_reject_unrelated_game(self):
        image = Image("SLUS-21236")
        del image.entries["MOV/MV1/KAIDO_OP.PSS"]
        with self.assertRaises(ValueError):
            disc.inspect(image)

    def test_reject_invalid_elf(self):
        image = Image("SLUS-21236")
        image.add(image.program, b"invalid executable")
        with self.assertRaises(ValueError):
            disc.inspect(image)

    def test_a_cut_image_is_refused_and_one_without_its_padding_is_not(self):
        image = Image("SLUS-21236")
        image.add("MOV/LAST.DAT", b"film" * 2048)
        disc.inspect(image)
        image.size -= 1
        with self.assertRaisesRegex(ValueError, "incomplete.*MOV/LAST.DAT"):
            disc.inspect(image)
        image = Image("SLUS-21236")
        image.add("DUMMY.BIN", bytes(8192))
        image.size -= 8192
        disc.inspect(image)

    def test_truncated_data(self):
        image = Image("PBPX-95506")
        image.size -= 1
        with self.assertRaises(ValueError):
            disc.inspect(image)

    def test_ambiguous_boot(self):
        image = Image("SLUS-21236")
        image.add("SYSTEM.CNF", b"BOOT2=cdrom0:/SLUS_212.36;1\n" * 2)
        with self.assertRaises(ValueError):
            disc.inspect(image)

    def test_case_alias(self):
        image = Image("SLUS-21236")
        image.add("system.cnf", b"alias")
        with self.assertRaises(ValueError):
            disc.inspect(image)

    def test_unrelated_loader(self):
        image = Image("SLUS-21236")
        image.add("SYSTEM.CNF", b"BOOT2=cdrom0:/LOADER.00;1\n")
        with self.assertRaises(ValueError):
            disc.inspect(image)
