#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 JizzyRivers and Warthog's contributors
# Part of Warthog: under its license, with its console SDK permission (README.md, "License").
"""The bots' sections (--xbox-bots: include/bots/xbox_bots_section.h): the console loads them only while it
hosts a game with bots (game/xbox_bots.c), so the XBE marks them as not loaded at boot. This clears their
preload flag in default.xbe, after cxbe, and checks halo.map: what is in the sections is the bots' own (a
function or constant another unit uses there would be missing until a host loads them), and says their sizes.
usage: xbox_bots_sections.py default.xbe halo.map"""
import re, struct, sys

SECTIONS = ("XBOTS", "XBOTSB")
BOTS_OBJECTS = re.compile(r"^(mpbots[a-z_]*|ai_nav)\.c\.obj$")
PRELOAD = 0x2

xbe_path, map_path = sys.argv[1:3]

# the map: which numbered sections are the bots', and what is in them
numbers, problems = {}, []
for line in open(map_path, errors="replace"):
    m = re.match(r"^\s*([0-9a-fA-F]{4}):[0-9a-fA-F]{8}\s+[0-9a-fA-F]{8}H\s+(\S+)\s", line)
    if m and m.group(2) in ("XBOTS", "XBOTSR", "XBOTSD", "XBOTSB"):
        numbers[m.group(1)] = m.group(2)
if not numbers:
    sys.exit("xbox_bots_sections: halo.map has no bots sections")
for line in open(map_path, errors="replace"):
    m = re.match(r"^\s*([0-9a-fA-F]{4}):[0-9a-fA-F]{8}\s+(\S+)\s+[0-9a-fA-F]{8,16}\s+(?:f\s+)?(?:i\s+)?(\S+)\s*$", line)
    if m and m.group(1) in numbers and not BOTS_OBJECTS.match(m.group(3)):
        problems.append(f"{m.group(2)} ({m.group(3)})")
if problems:
    sys.exit("xbox_bots_sections: not the bots' own, in their sections: " + ", ".join(problems[:20]))

# the XBE: its section headers, by their names
data = bytearray(open(xbe_path, "rb").read())
base = struct.unpack_from("<I", data, 0x104)[0]
count = struct.unpack_from("<I", data, 0x11C)[0]
headers = struct.unpack_from("<I", data, 0x120)[0] - base
found = {}
for index in range(count):
    at = headers + index * 0x38
    flags, address, size = struct.unpack_from("<III", data, at)
    name_at = struct.unpack_from("<I", data, at + 0x14)[0] - base
    name = bytes(data[name_at:data.index(b"\0", name_at)]).decode("ascii", "replace")
    if name in SECTIONS:
        struct.pack_into("<I", data, at, flags & ~PRELOAD)
        found[name] = size
missing = [name for name in SECTIONS if name not in found]
if missing:
    sys.exit("xbox_bots_sections: default.xbe has no section " + ", ".join(missing))
open(xbe_path, "wb").write(data)
print("xbox_bots_sections: " + ", ".join(f"{name} {size // 1024} KB" for name, size in found.items()) +
      ", loaded only by a host with bots")
