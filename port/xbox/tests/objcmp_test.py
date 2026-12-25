"""tools/xbox_objcmp.py: two builds' objects compared by section and symbol,
relocations by target name, paths and build dates left out, moved files
paired by what they define.

    python3 port/xbox/tests/objcmp_test.py
"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import xbox_objcmp  # noqa: E402

TEXT = 0x60000020 | 0x1000   # code, execute, read, COMDAT
RDATA = 0x40000040 | 0x1000  # initialized data, read, COMDAT


def coff(sections, symbols):
    """an i386 COFF object: sections [(name, data, flags, [(offset, symbol, type)])],
    symbols [(name, value, section number, class, type)], each section's own
    symbol made here first"""
    strings = bytearray(4)

    def name_field(name, section=False):
        raw = name.encode()
        if len(raw) <= 8:
            return raw.ljust(8, b"\0")
        offset = len(strings)
        strings.extend(raw + b"\0")
        if section:
            return f"/{offset}".encode().ljust(8, b"\0")
        return b"\0\0\0\0" + struct.pack("<I", offset)

    table = []
    for number, (name, data, flags, _) in enumerate(sections, 1):
        table.append(struct.pack("<8sIhHBB", name_field(name), 0, number, 0, 3, 1)
                     + struct.pack("<IHHIHBxxx", len(data), 0, 0, 0, 0, 2))
    first = len(table) * 2
    for name, value, section, storage, kind in symbols:
        table.append(struct.pack("<8sIhHBB", name_field(name), value, section, kind, storage, 0))
    symbol_count = first + len(symbols)

    header_size = 20 + 40 * len(sections)
    body = bytearray()
    headers = bytearray()
    for name, data, flags, relocs in sections:
        pointer = header_size + len(body)
        body.extend(data)
        rel_pointer = header_size + len(body)
        for offset, symbol, kind in relocs:
            body.extend(struct.pack("<IIH", offset, first + symbol, kind))
        headers.extend(struct.pack("<8sIIIIIIHHI", name_field(name, True), 0, 0, len(data), pointer,
                                   rel_pointer if relocs else 0, 0, len(relocs), 0, flags))
    symbol_table = header_size + len(body)
    out = struct.pack("<HHIIIHH", 0x14C, len(sections), 0, symbol_table, symbol_count, 0, 0)
    out += bytes(headers) + bytes(body) + b"".join(table)
    struct.pack_into("<I", strings, 0, len(strings))
    return out + bytes(strings)


def module(call_target="_helper", body=b"\x55\xe8\0\0\0\0\x5d\xc3", path="source/game/game.c", date="Dec 25 2026"):
    """a function that calls CALL_TARGET and names a path and a date"""
    return coff(
        [(".text", body, TEXT, [(2, 2, 0x14), (2, 3, 0x6)]),
         (".rdata", path.encode() + b"\0", RDATA, []),
         (".rdata", date.encode() + b"\0", RDATA, [])],
        [("_game_update", 0, 1, 2, 0x20),
         # (a literal's name hashes its text, as clang's do)
         (f"??_C@_0BD@{abs(hash(path)) % 99999}@path@", 0, 2, 2, 0),
         (call_target, 0, 0, 2, 0x20),
         (f"??_C@_0M@{abs(hash(date)) % 99999}@date@", 0, 3, 2, 0)])


class Compare(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.dir = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def write(self, side, name, data):
        path = self.dir / side / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def compare(self):
        return xbox_objcmp.compare_folders(self.dir / "base", self.dir / "head", xbox_objcmp.IGNORED)

    def test_the_same(self):
        self.write("base", "game/source/game/game.c.obj", module())
        self.write("head", "game/source/game/game.c.obj", module())
        report = self.compare()
        self.assertEqual((report["same"], report["changed"]), (1, []))

    def test_a_move_with_its_path_and_date(self):
        self.write("base", "game/source/game/game.c.obj", module())
        self.write("head", "game/port/common/game/game.c.obj",
                   module(path="port/common/game/game.c", date="Dec 26 2026"))
        report = self.compare()
        self.assertEqual(report["changed"], [])
        self.assertEqual(report["moved"], [{"base": "game/source/game/game.c.obj",
                                            "head": "game/port/common/game/game.c.obj"}])
        self.assertEqual(xbox_objcmp.main(["--compare", str(self.dir / "base"), str(self.dir / "head")]), 0)

    def test_a_new_call(self):
        self.write("base", "a.c.obj", module())
        self.write("head", "a.c.obj", module(call_target="_platform_file_open"))
        report = self.compare()
        [change] = report["changed"]
        [section] = change["sections"]
        self.assertEqual(section["section"], ".text:_game_update")
        self.assertEqual(section["new_calls"], ["_platform_file_open"])
        self.assertEqual(xbox_objcmp.main(["--compare", str(self.dir / "base"), str(self.dir / "head")]), 1)

    def test_a_bigger_function(self):
        self.write("base", "a.c.obj", module())
        self.write("head", "a.c.obj", module(body=b"\x55\xe8\0\0\0\0\x90\x5d\xc3"))
        [section] = self.compare()["changed"][0]["sections"]
        self.assertEqual((section["before"], section["after"], section["new_calls"]), (8, 9, []))

    def test_an_object_only_in_one(self):
        self.write("base", "a.c.obj", module())
        self.write("head", "a.c.obj", module())
        self.write("head", "b.c.obj", coff([(".text", b"\xc3", TEXT, [])], [("_other", 0, 1, 2, 0x20)]))
        self.assertEqual(self.compare()["only_head"], ["b.c.obj"])

    def test_the_build_stamp_is_left_out(self):
        self.write("base", "gen/xbox_build_stamp.c.obj", module())
        self.write("head", "gen/xbox_build_stamp.c.obj", module(call_target="_x"))
        self.assertEqual(self.compare()["changed"], [])

    def test_not_coff(self):
        self.write("base", "a.c.obj", b"\x7fELF" + bytes(40))
        self.write("head", "a.c.obj", module())
        self.assertEqual(xbox_objcmp.main(["--compare", str(self.dir / "base"), str(self.dir / "head")]), 2)


if __name__ == "__main__":
    unittest.main()
