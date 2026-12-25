"""tools/xbox_size.py: an XBE's image and section sizes and a link map's
objects and functions, against a baseline; growth fails without a reason.
And the boot log's free memory against baseline/xbox-memory.txt.

    python3 port/xbox/tests/size_test.py
"""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import xbox_size  # noqa: E402

BASE = 0x10000


def xbe(image: int, sections) -> bytes:
    """an XBE with only what xbox_size reads: the sizes and section headers"""
    data = bytearray(0x400)
    data[:4] = b"XBEH"
    table = 0x200
    names = 0x300
    struct.pack_into("<IIII", data, 0x104, BASE, 0x400, image, 0x178)
    struct.pack_into("<II", data, 0x11C, len(sections), BASE + table)
    for index, (name, virtual, raw) in enumerate(sections):
        struct.pack_into("<IIIIII", data, table + index * 0x38, 6, 0, virtual, 0, raw, BASE + names)
        data[names:names + len(name) + 1] = name.encode() + b"\0"
        names += len(name) + 1
    return bytes(data)


MAP = """ halo

 Start         Length     Name                   Class
 0001:00000000 00000100H .text                   CODE
 0002:00000000 00000040H .rdata                  DATA
 0003:00000000 00000020H .data                   DATA
 0003:00000020 00000080H .bss                    DATA
 0004:00000000 00000010H D3D                     CODE

  Address         Publics by Value              Rva+Base               Lib:Object

 0000:00000000       __except_list              0000000000000000     <absolute>
 0001:00000000       _first                     0000000000011000     a.c.obj
 0001:00000030       _second                    0000000000011030     a.c.obj
 0001:00000030       _folded                    0000000000011030     b.c.obj
 0001:00000080       _third                     0000000000011080     b.c.obj
 0002:00000000       _table                     0000000000012000     a.c.obj
 0003:00000020       _big                       0000000000013020     b.c.obj
 0004:00000000       _sdk                       0000000000014000     d3d8:obj\\i386\\x.obj

 entry point at         0001:00000000
"""

SECTIONS = [(".text", 0x2000, 0x1f00), (".rdata", 0x1000, 0x800), (".data", 0x3000, 0x100)]


class Size(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.dir = Path(self.folder.name)
        self.map = self.dir / "halo.map"
        self.map.write_text(MAP)
        self.baseline = self.dir / "baseline.json"
        self.write_xbe(0x8000, SECTIONS)
        self.assertEqual(xbox_size.main(["--xbe", str(self.xbe), "--map", str(self.map),
                                         "--write", str(self.baseline), "--label", "game=abc"]), 0)

    def tearDown(self):
        self.folder.cleanup()

    def write_xbe(self, image, sections):
        self.xbe = self.dir / "default.xbe"
        self.xbe.write_bytes(xbe(image, sections))

    def check(self, *extra):
        return xbox_size.main(["--xbe", str(self.xbe), "--map", str(self.map), "--baseline", str(self.baseline),
                               "--reason", "", *extra])

    def test_the_baseline_file(self):
        document = json.loads(self.baseline.read_text())
        self.assertEqual(document["game"], "abc")
        self.assertEqual(document["image"]["size_of_image"], 0x8000)
        self.assertEqual(document["sections"][".text"], {"virtual": 0x2000, "raw": 0x1f00})
        self.assertEqual(document["groups"][".bss"], 0x80)
        # sizes run to the next place; a folded name is counted once
        self.assertEqual(document["functions"], {"_first@a.c.obj": 0x30, "_second@a.c.obj": 0x50,
                                                 "_third@b.c.obj": 0x80})
        self.assertEqual(document["objects"]["a.c.obj"], {".text": 0x80, ".rdata": 0x40})
        self.assertEqual(document["objects"]["b.c.obj"], {".text": 0x80, ".bss": 0x80})
        # the SDK's members are not named
        self.assertEqual(document["objects"]["(libraries)"], {"D3D": 0x10})
        self.assertNotIn("x.obj", self.baseline.read_text())

    def test_the_same_passes(self):
        self.assertEqual(self.check(), 0)

    def test_a_bigger_section_fails(self):
        self.write_xbe(0x8000, [(".text", 0x3000, 0x2f00)] + SECTIONS[1:])
        self.assertEqual(self.check(), 1)

    def test_a_bigger_image_fails(self):
        self.write_xbe(0x9000, SECTIONS)
        self.assertEqual(self.check(), 1)

    def test_a_new_section_fails(self):
        self.write_xbe(0x8000, SECTIONS + [("EXTRA", 0x1000, 0x10)])
        self.assertEqual(self.check(), 1)

    def test_a_reason_or_report_only_passes(self):
        self.write_xbe(0x9000, SECTIONS)
        self.assertEqual(self.check("--reason", "the new lobby"), 0)
        self.assertEqual(self.check("--report-only"), 0)

    def test_smaller_passes(self):
        self.write_xbe(0x7000, [(".text", 0x1000, 0xf00)] + SECTIONS[1:])
        self.assertEqual(self.check(), 0)

    def test_the_report(self):
        self.write_xbe(0x9000, SECTIONS)
        report = self.dir / "report.json"
        summary = self.dir / "summary.md"
        self.assertEqual(self.check("--report-only", "--report", str(report), "--summary", str(summary)), 0)
        self.assertEqual(json.loads(report.read_text())["grew"], ["image: 32768 -> 36864 (+4096)"])
        self.assertIn("reported only", summary.read_text())

    def test_not_an_xbe(self):
        self.xbe.write_bytes(b"MZ" + bytes(0x400))
        self.assertEqual(self.check(), 2)


BOOT_LOG = """12.25.26 12:24:18  rasterizer: debug geometry off
boot: started: 1612 KB free at the main loop
boot: memory: texture cache 19456 KB (the smallest), 1612 KB free at the main loop against 1592 KB expected
boot: players: 32, the main loop: 1612 KB free, largest free block 1600 KB, game state 468 of 3231744 bytes used
12.25.26 12:24:22  network: XNet started with a 160 KB pool (40 pages), 1188 KB free
boot: heap: 64 KB for xbox_p2p.c (thread stack),#0, 1124 KB free
boot: heap: 32 KB for later.c, 1092 KB free
"""


class Memory(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.dir = Path(self.folder.name)
        self.log = self.dir / "debug.txt"
        self.log.write_text(BOOT_LOG)
        self.baseline = self.dir / "xbox-memory.txt"

    def tearDown(self):
        self.folder.cleanup()

    def check(self, baseline_text, *extra):
        self.baseline.write_text(baseline_text)
        return xbox_size.main(["--boot-log", str(self.log), "--memory-baseline", str(self.baseline),
                               "--reason", "", *extra])

    def test_the_lines(self):
        self.assertEqual(xbox_size.read_boot_log(BOOT_LOG), {
            "main_loop_free_kb": 1612, "texture_cache_kb": 19456, "largest_free_block_kb": 1600,
            "network_free_kb": 1188, "after_heap_free_kb": 1124})

    def test_at_or_above_passes(self):
        self.assertEqual(self.check("# a note\nmain_loop_free_kb 1612\nnetwork_free_kb 1000\n"), 0)

    def test_less_fails(self):
        self.assertEqual(self.check("main_loop_free_kb 1700\n"), 1)
        self.assertEqual(self.check("texture_cache_kb 20480\n"), 1)
        self.assertEqual(self.check("main_loop_free_kb 1700\n", "--reason", "Delta's buffers"), 0)
        self.assertEqual(self.check("main_loop_free_kb 1700\n", "--report-only"), 0)

    def test_a_missing_line_fails(self):
        self.assertEqual(self.check("blood_gulch_free_kb 300\n"), 1)

    def test_no_boot_line(self):
        self.log.write_text("nothing\n")
        self.assertEqual(self.check("main_loop_free_kb 1\n"), 2)


if __name__ == "__main__":
    unittest.main()
