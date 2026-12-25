#!/usr/bin/env python3
"""The original Xbox build's size, against a baseline (baseline/xbox-size.json).

    python3 tools/xbox_size.py --xbe build/xbox/default.xbe [--map build/xbox/halo.map]
        [--baseline baseline/xbox-size.json] [--reason TEXT] [--report-only]
        [--write FILE] [--report FILE] [--summary FILE] [--top N] [--label KEY=VALUE ...]

What it measures:
  - the XBE: its image size (the header's SizeOfImage, what the kernel maps
    before the game runs), its file size, and each section's virtual size
    (what it takes in memory, .bss included in .data's) and raw size (what
    it takes on the disc);
  - with the link map (lld-link /map, port/xbox/build.py writes halo.map):
    each output group's length (.text, .rdata, .data, .bss and the rest),
    each object's size in each group, and each function's size in .text.
    A symbol's size is the distance to the next symbol in its section, so
    it includes the padding after it. The SDK's libraries are summed as one
    "(libraries)" object, by group, and their members are not listed.

What fails (exit status 1): the image size or any section's virtual size
bigger than the baseline's, unless a reason is given (--reason, or the
SIZE_REASON variable). With a reason, or --report-only, growth is reported
and the run passes. A smaller build passes and says so: lower the baseline
in a follow-up (--write makes the new file). Sections are page-aligned in
the image, so a few bytes more only show when they cross a page; the map's
groups, objects and functions are reported to the byte, never enforced.

The free memory, from the xemu boot check's debug.txt (tools/xemu_boot.py,
no maps, so the main loop and after the network start; the Blood Gulch
numbers come from a run with maps, off CI):

    python3 tools/xbox_size.py --boot-log boot-test/debug.txt
        --memory-baseline baseline/xbox-memory.txt [--reason TEXT] [--report-only] [--summary FILE]

fails when any number is below the baseline's (less free memory), with the
same reason and report-only rules; --write FILE writes the numbers in the
baseline's format.

--write FILE writes this build's measure in the baseline's format (the
file to commit as baseline/xbox-size.json). --report FILE writes the
comparison as JSON, --summary FILE appends it as Markdown (a run's
$GITHUB_STEP_SUMMARY). --label game=SHA adds a line to the written file.

Exit status 0 when nothing grew (or growth is allowed), 1 when it grew,
2 when an input is missing or can't be read.
"""
import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

FORMAT = 1
LIBRARIES = "(libraries)"

# an XBE's image header (the fields this reads) and its section headers
XBE_MAGIC = b"XBEH"
XBE_BASE = 0x104            # base address, size of headers, size of image, size of image header
XBE_SECTIONS = 0x11C        # number of sections, address of the section headers
XBE_SECTION_HEADER = 0x38   # flags, virtual address, virtual size, raw address, raw size, name address, ...

# the map's lines: an output group (" 0001:00000000 002a4321H .text  CODE")
# and a symbol (" 0001:00000060  _name  0000000000011060  [f] [i] object")
MAP_GROUP = re.compile(r"^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+([0-9a-fA-F]{8})H\s+(\S+)\s+(CODE|DATA)\s*$")
MAP_SYMBOL = re.compile(r"^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{8,16})\s+(?:f\s+)?(?:i\s+)?(\S.*?)\s*$")


class SizeError(Exception):
    pass


def read_xbe(data: bytes) -> Dict:
    """the image header's sizes and each section's, by name, in the XBE's order"""
    if len(data) < 0x180 or data[:4] != XBE_MAGIC:
        raise SizeError("not an XBE (no XBEH at its start)")
    base, headers, image, _ = struct.unpack_from("<IIII", data, XBE_BASE)
    count, table = struct.unpack_from("<II", data, XBE_SECTIONS)
    sections: Dict[str, Dict[str, int]] = {}
    for index in range(count):
        offset = table - base + index * XBE_SECTION_HEADER
        if offset < 0 or offset + XBE_SECTION_HEADER > len(data):
            raise SizeError(f"section header {index} is outside the file")
        _, _, virtual, _, raw, name_address = struct.unpack_from("<IIIIII", data, offset)
        start = name_address - base
        end = data.find(b"\0", start)
        if start < 0 or end < 0:
            raise SizeError(f"section {index}'s name is outside the file")
        name = data[start:end].decode("ascii", "replace")
        if name in sections:
            name = f"{name}#{index}"
        sections[name] = {"virtual": virtual, "raw": raw}
    return {"image": {"size_of_image": image, "headers": headers, "file": len(data)}, "sections": sections}


def _object_key(owner: str) -> Optional[str]:
    """the object a symbol is counted under: ours by file name, the SDK's
    libraries (lib:member) as one, the linker's own not at all"""
    if owner.startswith("<"):
        return None
    if ":" in owner:
        return LIBRARIES
    return owner.replace("\\", "/").rsplit("/", 1)[-1]


def read_map(text: str) -> Dict:
    """the map's groups, each object's size per group and each .text
    function's size"""
    groups: List[Tuple[int, int, int, str]] = []
    symbols: List[Tuple[int, int, str, str]] = []
    for line in text.splitlines():
        match = MAP_GROUP.match(line)
        if match:
            groups.append((int(match.group(1), 16), int(match.group(2), 16), int(match.group(3), 16), match.group(4)))
            continue
        match = MAP_SYMBOL.match(line)
        if match and groups:
            segment = int(match.group(1), 16)
            if segment == 0:
                continue
            symbols.append((segment, int(match.group(2), 16), match.group(3), match.group(5)))
    if not groups:
        raise SizeError("no output groups in the map (not an lld-link /map file?)")

    group_size: Dict[str, int] = {}
    for _, _, length, name in groups:
        group_size[name] = group_size.get(name, 0) + length

    def group_of(segment: int, offset: int) -> Optional[Tuple[str, int]]:
        """a place's group and where that group ends"""
        found = None
        for g_segment, start, length, name in groups:
            if g_segment == segment and start <= offset < start + max(length, 1):
                found = (name, start + length)
        return found

    # each distinct place once (identical code folding gives several names
    # one place): the first name there in the map's order, by its object
    first: Dict[Tuple[int, int], Tuple[str, str]] = {}
    for segment, offset, name, owner in symbols:
        first.setdefault((segment, offset), (name, owner))
    places = sorted(first)

    objects: Dict[str, Dict[str, int]] = {}
    functions: Dict[str, int] = {}
    for index, (segment, offset) in enumerate(places):
        group = group_of(segment, offset)
        if group is None:
            continue
        group_name, group_end = group
        end = group_end
        if index + 1 < len(places) and places[index + 1][0] == segment:
            end = min(end, places[index + 1][1])
        size = max(end - offset, 0)
        name, owner = first[(segment, offset)]
        key = _object_key(owner)
        if key is None:
            continue
        sizes = objects.setdefault(key, {})
        sizes[group_name] = sizes.get(group_name, 0) + size
        if group_name == ".text" and key != LIBRARIES:
            functions[f"{name}@{key}"] = size
    return {"groups": group_size,
            "objects": {key: dict(sorted(objects[key].items())) for key in sorted(objects)},
            "functions": dict(sorted(functions.items()))}


def measure(xbe: Path, map_path: Optional[Path]) -> Dict:
    try:
        result = read_xbe(xbe.read_bytes())
    except OSError as error:
        raise SizeError(f"can't read {xbe}: {error}")
    if map_path is not None:
        try:
            result.update(read_map(map_path.read_text(errors="replace")))
        except OSError as error:
            raise SizeError(f"can't read {map_path}: {error}")
    return result


def baseline_document(measured: Dict, labels: Dict[str, str]) -> Dict:
    document = {"xbox_size": FORMAT}
    document.update(labels)
    for key in ("image", "sections", "groups", "objects", "functions"):
        if key in measured:
            document[key] = measured[key]
    return document


def write_json(path: Path, document: Dict) -> None:
    # one key a line (objects and functions by name), so a baseline's diff shows each change
    path.write_text(json.dumps(document, indent=1, sort_keys=False) + "\n")


def _delta_rows(old: Dict[str, int], new: Dict[str, int]) -> List[Tuple[str, int, int]]:
    rows = []
    for key in sorted(set(old) | set(new)):
        before, after = old.get(key, 0), new.get(key, 0)
        if before != after:
            rows.append((key, before, after))
    return rows


def compare(baseline: Dict, measured: Dict, top: int) -> Dict:
    """what grew past the baseline (enforced), and what changed (reported)"""
    grew: List[str] = []
    shrank: List[str] = []
    image_before = baseline.get("image", {}).get("size_of_image")
    image_after = measured["image"]["size_of_image"]
    if image_before is not None:
        if image_after > image_before:
            grew.append(f"image: {image_before} -> {image_after} (+{image_after - image_before})")
        elif image_after < image_before:
            shrank.append(f"image: {image_before} -> {image_after} ({image_after - image_before})")
    sections = []
    old_sections = baseline.get("sections", {})
    for name, sizes in measured["sections"].items():
        old = old_sections.get(name)
        before = old["virtual"] if old else 0
        after = sizes["virtual"]
        sections.append({"section": name, "before": before, "after": after,
                         "raw_before": old["raw"] if old else 0, "raw_after": sizes["raw"]})
        if after > before:
            grew.append(f"section {name}: {before} -> {after} (+{after - before})")
        elif after < before:
            shrank.append(f"section {name}: {before} -> {after} ({after - before})")
    for name in old_sections:
        if name not in measured["sections"]:
            sections.append({"section": name, "before": old_sections[name]["virtual"], "after": 0,
                             "raw_before": old_sections[name]["raw"], "raw_after": 0})
            shrank.append(f"section {name}: gone")

    report = {"grew": grew, "shrank": shrank, "image": {"before": image_before, "after": image_after},
              "sections": sections}
    if "groups" in measured and "groups" in baseline:
        report["groups"] = [{"group": k, "before": b, "after": a}
                            for k, b, a in _delta_rows(baseline["groups"], measured["groups"])]
    if "objects" in measured and "objects" in baseline:
        def total(sizes: Dict[str, Dict[str, int]]) -> Dict[str, int]:
            return {name: sum(by_group.values()) for name, by_group in sizes.items()}
        rows = _delta_rows(total(baseline["objects"]), total(measured["objects"]))
        rows.sort(key=lambda row: -abs(row[2] - row[1]))
        report["objects"] = [{"object": k, "before": b, "after": a} for k, b, a in rows[:top]]
    if "functions" in measured and "functions" in baseline:
        rows = _delta_rows(baseline["functions"], measured["functions"])
        rows.sort(key=lambda row: -abs(row[2] - row[1]))
        report["functions"] = [{"function": k, "before": b, "after": a} for k, b, a in rows[:top]]
        report["functions_changed"] = len(rows)
    return report


def _signed(value: int) -> str:
    return f"+{value}" if value > 0 else str(value)


def markdown(report: Dict, measured: Dict, allowed: str, report_only: bool) -> str:
    lines = ["### Original Xbox size", ""]
    image = report["image"]
    if image["before"] is None:
        lines.append(f"Image {image['after']} bytes (no baseline).")
    else:
        lines.append(f"Image {image['after']} bytes, baseline {image['before']} "
                     f"({_signed(image['after'] - image['before'])}).")
    lines += ["", "| Section | Baseline | This build | Change | On disc |", "|---|---:|---:|---:|---:|"]
    for row in report["sections"]:
        lines.append(f"| {row['section']} | {row['before']} | {row['after']} | {_signed(row['after'] - row['before'])} "
                     f"| {_signed(row['raw_after'] - row['raw_before'])} |")
    for key, title, name in (("groups", "Map group", "group"), ("objects", "Object", "object"),
                             ("functions", "Function", "function")):
        rows = report.get(key)
        if rows:
            lines += ["", f"| {title} | Baseline | This build | Change |", "|---|---:|---:|---:|"]
            for row in rows:
                lines.append(f"| `{row[name]}` | {row['before']} | {row['after']} | {_signed(row['after'] - row['before'])} |")
    if "functions_changed" in report:
        lines += ["", f"{report['functions_changed']} functions changed size."]
    if "objects" not in report and "objects" in measured:
        lines += ["", "The baseline has no objects or functions yet: the build's own are in the size report."]
    lines.append("")
    if report["grew"]:
        if allowed:
            lines.append(f"Bigger than the baseline, allowed: {allowed}")
        elif report_only:
            lines.append("Bigger than the baseline (reported only).")
        else:
            lines.append("**Bigger than the baseline.** Give the pull request a `Size:` line with the reason, "
                         "and raise baseline/xbox-size.json (this run's size report has the new file).")
    elif report["shrank"]:
        lines.append("Smaller than the baseline: lower baseline/xbox-size.json in a follow-up "
                     "(this run's size report has the new file).")
    else:
        lines.append("The same as the baseline.")
    return "\n".join(lines) + "\n"


# the boot's memory lines (port/xbox/src/xbox_memory.c, xbox_boot_log), each
# a number of KB (free, or the texture cache's); the first match of each counts
MEMORY_LINES = (
    ("main_loop_free_kb", re.compile(r"^boot: started: (\d+) KB free at the main loop")),
    # (the texture cache is sized to what is left, so growth shows here
    # before it shows at the main loop)
    ("texture_cache_kb", re.compile(r"^boot: memory: texture cache (\d+) KB")),
    ("largest_free_block_kb", re.compile(r"^boot: players: .*largest free block (\d+) KB")),
    ("network_free_kb", re.compile(r"network: XNet started with .*, (\d+) KB free")),
    ("after_heap_free_kb", re.compile(r"^boot: heap: .*, (\d+) KB free")),
)


def read_boot_log(text: str) -> Dict[str, int]:
    found: Dict[str, int] = {}
    for line in text.splitlines():
        for key, pattern in MEMORY_LINES:
            match = pattern.search(line)
            if match and key not in found:
                found[key] = int(match.group(1))
    return found


def read_memory_baseline(text: str) -> Dict[str, int]:
    values: Dict[str, int] = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            key, _, value = line.partition(" ")
            values[key] = int(value.strip())
    return values


def memory_main(args) -> int:
    try:
        measured = read_boot_log(args.boot_log.read_text(errors="replace"))
    except OSError as error:
        print(f"xbox_size: can't read {args.boot_log}: {error}", file=sys.stderr)
        return 2
    if "main_loop_free_kb" not in measured:
        print(f"xbox_size: {args.boot_log} has no \"boot: started\" line", file=sys.stderr)
        return 2
    if args.write:
        args.write.write_text("".join(f"{key} {value}\n" for key, value in measured.items()))
    if args.memory_baseline is None:
        print(json.dumps(measured, indent=1))
        return 0
    try:
        baseline = read_memory_baseline(args.memory_baseline.read_text())
    except (OSError, ValueError) as error:
        print(f"xbox_size: can't read the memory baseline {args.memory_baseline}: {error}", file=sys.stderr)
        return 2
    lines = ["### Original Xbox free memory (xemu, no maps)", "",
             "| Where | Baseline KB | This build KB | Change |", "|---|---:|---:|---:|"]
    less = []
    for key, before in baseline.items():
        after = measured.get(key)
        if after is None:
            lines.append(f"| {key} | {before} | missing | |")
            less.append(f"{key}: missing from the boot log")
            continue
        lines.append(f"| {key} | {before} | {after} | {_signed(after - before)} |")
        if after < before:
            less.append(f"{key}: {before} -> {after} KB ({after - before})")
    reason = args.reason.strip()
    lines.append("")
    if less and reason:
        lines.append(f"Less free memory than the baseline, allowed: {reason}")
    elif less and args.report_only:
        lines.append("Less free memory than the baseline (reported only).")
    elif less:
        lines.append("**Less free memory than the baseline.** Give the pull request a `Size:` line with the "
                     "reason, and lower baseline/xbox-memory.txt.")
    else:
        lines.append("At or above the baseline.")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if args.summary:
        with args.summary.open("a") as summary:
            summary.write(text)
    if less and not reason and not args.report_only:
        for line in less:
            print(f"xbox_size: less free memory than the baseline: {line}", file=sys.stderr)
        return 1
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--xbe", type=Path)
    parser.add_argument("--boot-log", type=Path)
    parser.add_argument("--memory-baseline", type=Path)
    parser.add_argument("--map", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--reason", default=os.environ.get("SIZE_REASON", ""))
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--write", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--top", type=int, default=25)
    parser.add_argument("--label", action="append", default=[], metavar="KEY=VALUE")
    args = parser.parse_args(argv)
    if args.boot_log is not None:
        return memory_main(args)
    if args.xbe is None:
        parser.error("--xbe or --boot-log")

    labels = {}
    for label in args.label:
        key, _, value = label.partition("=")
        if not key or not value:
            parser.error(f"--label {label}: KEY=VALUE")
        labels[key] = value
    try:
        measured = measure(args.xbe, args.map)
    except SizeError as error:
        print(f"xbox_size: {error}", file=sys.stderr)
        return 2
    if args.write:
        write_json(args.write, baseline_document(measured, labels))

    if args.baseline is None:
        print(json.dumps({"image": measured["image"], "sections": measured["sections"],
                          "groups": measured.get("groups", {})}, indent=1))
        return 0
    try:
        baseline = json.loads(args.baseline.read_text())
    except (OSError, ValueError) as error:
        print(f"xbox_size: can't read the baseline {args.baseline}: {error}", file=sys.stderr)
        return 2
    if baseline.get("xbox_size") != FORMAT:
        print(f"xbox_size: {args.baseline} is not a format {FORMAT} baseline", file=sys.stderr)
        return 2

    report = compare(baseline, measured, args.top)
    reason = args.reason.strip()
    report["reason"] = reason
    text = markdown(report, measured, reason, args.report_only)
    print(text, end="")
    if args.report:
        write_json(args.report, report)
    if args.summary:
        with args.summary.open("a") as summary:
            summary.write(text)
    if report["grew"] and not reason and not args.report_only:
        for line in report["grew"]:
            print(f"xbox_size: bigger than the baseline: {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
