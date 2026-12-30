#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 JizzyRivers and Warthog's contributors
# Part of Warthog: under its license, with its console SDK permission (README.md, "License").
"""Names a COFF object's sections again, in place (llvm-objcopy's --rename-section is ELF's only): the bots'
units' .text, .rdata, .data and .bss become the XBE sections of their own (include/bots/xbox_bots_section.h,
build.py). Each section keeps its own header and COMDAT, so what nothing uses is still left out.
usage: xbox_rename_sections.py object.obj OLD=NEW..."""
import struct, sys

path, pairs = sys.argv[1], dict(pair.split("=", 1) for pair in sys.argv[2:])
data = bytearray(open(path, "rb").read())
count = struct.unpack_from("<H", data, 2)[0]
table = 20 + struct.unpack_from("<H", data, 16)[0]
for index in range(count):
    at = table + index * 40
    name = bytes(data[at:at + 8]).rstrip(b"\0").decode("ascii", "replace")
    if name in pairs:
        renamed = pairs[name].encode("ascii")
        if len(renamed) > 8:
            sys.exit(f"xbox_rename_sections: {pairs[name]} is longer than 8 characters")
        data[at:at + 8] = renamed.ljust(8, b"\0")
open(path, "wb").write(data)
