#!/usr/bin/env python3
"""Compares the original Xbox build's objects at two game commits: whether a
change (a file moved, an interface put in front of an Xbox call, an inline
shim) leaves the Xbox's code the same.

    python3 tools/xbox_objcmp.py --base REF --head REF [--work DIR] [--jobs N]
        [--keep] [--json FILE] [--summary FILE] [-- CONFIGURE ARGUMENTS...]
    python3 tools/xbox_objcmp.py --compare BASE_OBJ_DIR HEAD_OBJ_DIR [--json FILE] [--summary FILE]

The first form builds the game at both commits (the submodule's repository,
chupathingyce/, gives them: a branch, a tag or a commit it has) with this
repository's port, each in a folder of its own under DIR (default
build/objcmp), as `configure.py --console-port port/xbox` and `ninja xbox`
do, with the configure arguments after `--` (the SDK's, as for a normal
build: --oxdk, --xbox-d3d8, --console-no-debug-asserts, --console-players
32). Then it compares the two builds' build/xbox/obj, as the second form
does for two folders built already. The work folders are removed at the end
unless --keep.

How objects are compared: each object (COFF, built with function and data
sections) is paired with the one at the same place in the other build, or,
for one that moved, with the one that defines the same functions. In each
pair, every .text and .rdata section is compared by its symbol: its size,
its bytes with the relocated fields set aside, and its relocations' targets
by name. Debug sections are left out, and so are paths: a string literal
that names a source file compares as "<path>", so a moved file's assert
strings don't count. Sections with no symbol of their own compare by their
place among their kind, or as the associated section of the one they follow.

What it reports: the objects that are the same, the ones that moved, the
ones only in one build; for the others, each section that changed, its size
before and after, and each new call target (a function the head's code calls
or jumps to that the base's same function did not). Exit status 0 when every
object is the same (moves included), 1 when some differ, 2 on an error.
Both builds get the base commit's time as SOURCE_DATE_EPOCH, so __DATE__
and __TIME__ are the same in them; two folders built on different days can
still differ where the code computes with __DATE__ (console_https.c's
build date). Literals of __DATE__'s and __TIME__'s form compare as <date>
and <time>.
The build stamp's object (xbox_build_stamp.c) is left out; --ignore NAME
leaves out more (a file name, again for each).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
IGNORED = {"xbox_build_stamp.c.obj"}

# COFF (i386): what this reads
SCN_CNT_UNINITIALIZED = 0x80
SCN_LNK_REMOVE = 0x800
SCN_LNK_COMDAT = 0x1000
COMDAT_ASSOCIATIVE = 5
CLASS_EXTERNAL = 2
CLASS_STATIC = 3
TYPE_FUNCTION = 0x20
# relocation types and the bytes each one patches
REL_SIZES = {0x1: 2, 0x2: 2, 0x6: 4, 0x7: 4, 0x9: 2, 0xA: 2, 0xB: 4, 0xC: 4, 0xD: 1, 0x14: 4}
REL_CALL = 0x14       # IMAGE_REL_I386_REL32: call, jmp
REL_DIR32 = 0x6

STRING_LITERAL = "??_C@"
PATH = re.compile(r"(?:[A-Za-z]:)?(?:[\w.\-]+[/\\])+[\w.\-]+\.(?:c|h|cc|cpp|cxx|hpp|inl|inc)\b")


class ObjectError(Exception):
    pass


class Section:
    __slots__ = ("index", "name", "data", "relocs", "flags", "key", "parent", "symbols")

    def __init__(self, index, name, data, relocs, flags):
        self.index = index
        self.name = name
        self.data = data
        self.relocs = relocs      # [(offset, type, symbol index)]
        self.flags = flags
        self.key: Optional[str] = None
        self.parent: Optional[int] = None
        self.symbols: List[Tuple[int, str, int, int]] = []  # (value, name, class, type)


def _string(table: bytes, offset: int) -> str:
    end = table.find(b"\0", offset)
    return table[offset:end if end >= 0 else len(table)].decode("latin-1")


def read_coff(data: bytes):
    """sections (by number, from 1) and symbols (by index) of an object"""
    if len(data) >= 4 and data[:4] == b"\0\0\xff\xff":
        raise ObjectError("a /bigobj object (not read here)")
    if len(data) < 20:
        raise ObjectError("too short for COFF")
    machine, count, _, symbol_table, symbol_count, optional, _ = struct.unpack_from("<HHIIIHH", data, 0)
    if machine != 0x14C:
        raise ObjectError(f"machine {machine:#x}, not i386")
    strings_at = symbol_table + symbol_count * 18
    strings = data[strings_at:] if symbol_table else b""
    sections: Dict[int, Section] = {}
    at = 20 + optional
    for number in range(1, count + 1):
        raw_name, _, _, size, pointer, rel_pointer, _, rel_count, _, flags = struct.unpack_from(
            "<8sIIIIIIHHI", data, at)
        at += 40
        name = raw_name.rstrip(b"\0").decode("latin-1")
        if name.startswith("/") and name[1:].isdigit():
            name = _string(strings, int(name[1:]))
        body = b"" if flags & SCN_CNT_UNINITIALIZED else data[pointer:pointer + size]
        relocs = []
        for r in range(rel_count):
            offset, symbol, kind = struct.unpack_from("<IIH", data, rel_pointer + r * 10)
            relocs.append((offset, kind, symbol))
        sections[number] = Section(number, name, body, relocs, flags)
    symbols: Dict[int, Tuple[str, int, int, int, int]] = {}  # index: (name, value, section, class, type)
    index = 0
    while index < symbol_count:
        offset = symbol_table + index * 18
        raw = data[offset:offset + 8]
        if raw[:4] == b"\0\0\0\0":
            name = _string(strings, struct.unpack_from("<I", raw, 4)[0])
        else:
            name = raw.rstrip(b"\0").decode("latin-1")
        value, section, kind, storage, aux = struct.unpack_from("<IhHBB", data, offset + 8)
        symbols[index] = (name, value, section, storage, kind)
        if storage == CLASS_STATIC and aux and section > 0 and section in sections and value == 0 \
                and name == sections[section].name:
            # the section's own symbol: its aux record says which section a
            # COMDAT is associated with
            length, _, _, _, associated, selection = struct.unpack_from("<IHHIHB", data, offset + 18)
            if sections[section].flags & SCN_LNK_COMDAT and selection == COMDAT_ASSOCIATIVE:
                sections[section].parent = associated
        elif section > 0 and section in sections:
            sections[section].symbols.append((value, name, storage, kind))
        index += 1 + aux
    return sections, symbols


# __DATE__ and __TIME__ as literals (the builds below share a
# SOURCE_DATE_EPOCH, two folders built apart may not)
DATE = re.compile(r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [ 0-9]\d \d{4}$")
TIME = re.compile(r"^\d\d:\d\d:\d\d$")


def _normal_text(text: str) -> str:
    if DATE.match(text):
        return "<date>"
    if TIME.match(text):
        return "<time>"
    return PATH.sub("<path>", text)


def _literal_name(section: Section) -> str:
    """a string literal's name by what it says (paths as <path>), not its
    mangled name, which hashes the text"""
    text = section.data.rstrip(b"\0").decode("latin-1")
    return "str:" + _normal_text(text)


class Object:
    def __init__(self, path: Path):
        self.path = path
        try:
            self.sections, self.symbols = read_coff(path.read_bytes())
        except (OSError, struct.error) as error:
            raise ObjectError(f"{path}: {error}")
        except ObjectError as error:
            raise ObjectError(f"{path}: {error}")
        self._name_sections()

    def _name_sections(self):
        counts: Dict[str, int] = {}
        children: Dict[int, int] = {}
        for number in sorted(self.sections):
            section = self.sections[number]
            own = [s for s in section.symbols if not s[1].startswith("$") and not s[1].startswith(".L")]
            own.sort(key=lambda s: (s[0], s[2] != CLASS_EXTERNAL, s[3] != TYPE_FUNCTION))
            if own and own[0][1].startswith(STRING_LITERAL):
                section.key = f"{section.name}:{_literal_name(section)}"
            elif own:
                section.key = f"{section.name}:{own[0][1]}"
        for number in sorted(self.sections):
            section = self.sections[number]
            if section.key is not None:
                continue
            parent = self.sections.get(section.parent) if section.parent else None
            if parent is not None and parent.key is not None:
                n = children.get(parent.index, 0)
                children[parent.index] = n + 1
                section.key = f"{parent.key}+{section.name}#{n}"
            else:
                n = counts.get(section.name, 0)
                counts[section.name] = n + 1
                section.key = f"{section.name}#{n}"

    def target(self, symbol_index: int) -> str:
        """a relocation's target, by a name that is the same in both builds"""
        name, value, section, storage, _ = self.symbols.get(symbol_index, ("?", 0, 0, 0, 0))
        if section > 0 and section in self.sections:
            owner = self.sections[section]
            if storage == CLASS_STATIC and (name == owner.name or name.startswith("$") or name.startswith(".L")):
                return f"{owner.key}+{value}"
            if name.startswith(STRING_LITERAL):
                return _literal_name(owner)
        return name

    def compared(self) -> Dict[str, Dict]:
        """each .text and .rdata section by its key: size, bytes without the
        relocated fields, relocations by target"""
        result: Dict[str, Dict] = {}
        for section in self.sections.values():
            if not (section.name.startswith(".text") or section.name.startswith(".rdata")):
                continue
            if section.flags & SCN_LNK_REMOVE:
                continue
            body = bytearray(section.data)
            relocs = []
            calls: Set[str] = set()
            for offset, kind, symbol in section.relocs:
                width = REL_SIZES.get(kind, 4)
                addend = int.from_bytes(body[offset:offset + width], "little") if offset + width <= len(body) else 0
                body[offset:offset + width] = bytes(width)
                target = self.target(symbol)
                relocs.append((offset, kind, target, addend))
                if kind == REL_CALL or (kind == REL_DIR32 and target.startswith("__imp_")):
                    calls.add(target)
            if section.key.split(":", 1)[-1].startswith("str:"):
                digest = hashlib.sha256(section.key.encode()).hexdigest()
            else:
                digest = hashlib.sha256(bytes(body) + repr(relocs).encode()).hexdigest()
            key = section.key
            n = 1
            while key in result:
                key = f"{section.key}~{n}"
                n += 1
            result[key] = {"size": len(section.data), "hash": digest, "calls": calls}
        return result

    def defined(self) -> Set[str]:
        names = set()
        for section in self.sections.values():
            for _, name, storage, kind in section.symbols:
                # (a literal's or a constant's name says what it holds, not
                # what the file is)
                if storage == CLASS_EXTERNAL and not name.startswith((STRING_LITERAL, "__real@", "__xmm@", "$")):
                    names.add(name)
        return names


def objects_in(folder: Path, ignored: Set[str]) -> Dict[str, Path]:
    found = {}
    for path in sorted(folder.rglob("*.obj")):
        if path.name in ignored:
            continue
        found[path.relative_to(folder).as_posix()] = path
    return found


def pair(base: Dict[str, Path], head: Dict[str, Path], load) -> Tuple[List[Tuple[str, str]], List[str], List[str]]:
    """objects at the same place, then the moved ones by what they define"""
    pairs = [(name, name) for name in base if name in head]
    left = [name for name in base if name not in head]
    right = [name for name in head if name not in base]
    taken: Set[str] = set()
    only_base = []
    for name in left:
        defined = load("base", name).defined()
        best, best_score = None, 0.0
        for other in right:
            if other in taken:
                continue
            theirs = load("head", other).defined()
            if not defined and not theirs:
                score = 1.0 if Path(name).name == Path(other).name else 0.0
            else:
                score = len(defined & theirs) / max(len(defined | theirs), 1)
            if score > best_score:
                best, best_score = other, score
        if best is not None and best_score >= 0.5:
            pairs.append((name, best))
            taken.add(best)
        else:
            only_base.append(name)
    only_head = [name for name in right if name not in taken]
    return pairs, only_base, only_head


def compare_folders(base_dir: Path, head_dir: Path, ignored: Set[str]) -> Dict:
    base = objects_in(base_dir, ignored)
    head = objects_in(head_dir, ignored)
    cache: Dict[Tuple[str, str], Object] = {}

    def load(side: str, name: str) -> Object:
        if (side, name) not in cache:
            cache[(side, name)] = Object((base if side == "base" else head)[name])
        return cache[(side, name)]

    pairs, only_base, only_head = pair(base, head, load)
    same, moved, changed = [], [], []
    for base_name, head_name in sorted(pairs):
        old = load("base", base_name).compared()
        new = load("head", head_name).compared()
        sections = []
        for key in sorted(set(old) | set(new)):
            a, b = old.get(key), new.get(key)
            if a is not None and b is not None and a["hash"] == b["hash"]:
                continue
            sections.append({
                "section": key,
                "before": a["size"] if a else None,
                "after": b["size"] if b else None,
                "new_calls": sorted(b["calls"] - (a["calls"] if a else set())) if b else [],
            })
        if sections:
            changed.append({"base": base_name, "head": head_name, "sections": sections})
        elif base_name != head_name:
            moved.append({"base": base_name, "head": head_name})
        else:
            same.append(base_name)
        cache.pop(("base", base_name), None)
        cache.pop(("head", head_name), None)
    return {"same": len(same), "moved": moved, "only_base": only_base, "only_head": only_head, "changed": changed}


def text_report(report: Dict) -> str:
    lines = [f"Objects the same: {report['same']}, moved and the same: {len(report['moved'])}, "
             f"changed: {len(report['changed'])}, only in the base: {len(report['only_base'])}, "
             f"only in the head: {len(report['only_head'])}."]
    for move in report["moved"]:
        lines.append(f"  moved: {move['base']} -> {move['head']}")
    for name in report["only_base"]:
        lines.append(f"  only in the base: {name}")
    for name in report["only_head"]:
        lines.append(f"  only in the head: {name}")
    for change in report["changed"]:
        where = change["head"] if change["base"] == change["head"] else f"{change['base']} -> {change['head']}"
        lines.append(f"  changed: {where}")
        for section in change["sections"]:
            before = "-" if section["before"] is None else section["before"]
            after = "-" if section["after"] is None else section["after"]
            size = f"{before} -> {after}" if before != after else f"{after} (same size, other bytes)"
            line = f"    {section['section']}: {size}"
            if section["new_calls"]:
                line += "; new calls: " + ", ".join(section["new_calls"])
            lines.append(line)
    identical = not report["changed"] and not report["only_base"] and not report["only_head"]
    lines.append("The Xbox's objects are the same." if identical else "The Xbox's objects differ.")
    return "\n".join(lines) + "\n"


def run(command: List[str], cwd: Path, env: Optional[Dict[str, str]] = None) -> None:
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True, env=env)


def build(ref: str, folder: Path, configure: List[str], jobs: int, epoch: str) -> Path:
    """the port at this checkout, the game at REF, built in FOLDER, with
    __DATE__ and __TIME__ at EPOCH"""
    env = dict(os.environ, SOURCE_DATE_EPOCH=epoch)
    game = ROOT / "chupathingyce"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for name in ("port", "tools", "baseline"):
        if (ROOT / name).exists():
            (folder / name).symlink_to(ROOT / name)
    commit = subprocess.run(["git", "-C", str(game), "rev-parse", "--verify", f"{ref}^{{commit}}"],
                            stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
    # (a folder an earlier run left, --keep's, or one removed by hand)
    subprocess.run(["git", "-C", str(game), "worktree", "prune"], check=False)
    run(["git", "-C", str(game), "worktree", "add", "--force", "--detach", str(folder / "chupathingyce"), commit], ROOT)
    run([sys.executable, "chupathingyce/configure.py", "--console-port", "port/xbox", *configure], folder)
    run(["ninja", "-j", str(jobs), "xbox"], folder, env)
    return folder / "build" / "xbox" / "obj"


def remove(folder: Path) -> None:
    game = ROOT / "chupathingyce"
    if (folder / "chupathingyce").exists():
        subprocess.run(["git", "-C", str(game), "worktree", "remove", "--force", str(folder / "chupathingyce")])
    shutil.rmtree(folder, ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    configure: List[str] = []
    if "--" in argv:
        at = argv.index("--")
        argv, configure = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BASE_OBJ_DIR", "HEAD_OBJ_DIR"))
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "objcmp")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--ignore", action="append", default=[])
    parser.add_argument("--json", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args(argv)
    ignored = IGNORED | set(args.ignore)

    folders = []
    try:
        if args.compare:
            base_dir, head_dir = args.compare
        elif args.base and args.head:
            folders = [args.work / "base", args.work / "head"]
            # (both builds' dates the base commit's)
            epoch = subprocess.run(["git", "-C", str(ROOT / "chupathingyce"), "log", "-1", "--format=%ct", args.base],
                                   stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
            base_dir = build(args.base, folders[0], configure, args.jobs, epoch)
            head_dir = build(args.head, folders[1], configure, args.jobs, epoch)
        else:
            parser.error("--base and --head, or --compare BASE HEAD")
        for folder in (base_dir, head_dir):
            if not folder.is_dir():
                raise ObjectError(f"{folder} is not a folder")
        report = compare_folders(base_dir, head_dir, ignored)
    except (ObjectError, subprocess.CalledProcessError) as error:
        print(f"xbox_objcmp: {error}", file=sys.stderr)
        return 2
    finally:
        if not args.keep:
            for folder in folders:
                remove(folder)

    text = text_report(report)
    print(text, end="")
    if args.json:
        args.json.write_text(json.dumps(report, indent=1) + "\n")
    if args.summary:
        with args.summary.open("a") as summary:
            summary.write("### Original Xbox objects\n\n```\n" + text + "```\n")
    identical = not report["changed"] and not report["only_base"] and not report["only_head"]
    return 0 if identical else 1


if __name__ == "__main__":
    sys.exit(main())
