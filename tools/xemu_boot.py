#!/usr/bin/env python3
"""Boots a Warthog default.xbe in xemu, headless, with no game files, and
checks that it starts.

The test builds' check before they go out (.github/workflows/build.yml):
the XBE and its config.toml go on a disc image of their own (no maps, no
game files), the console boots it on an open BIOS (OXOS) with the xemu
dashboard's disk as its hard disk, and the run passes when the game's
debug.txt (E:\\TDATA\\<title>\\debug.txt, as D: is the read-only disc) says
the main loop started ("boot: started: ...") and the missing maps screen
is up ("missing maps screen: Maps missing"), with no halt. So the XBE
loaded, the kernel ran it, its memory fit, the network and Direct3D came
up, the settings were read and the menus' code ran. What the run saw is
kept in the output folder: debug.txt, a picture of the screen, xemu's
own log.

xemu keeps some of the disk's writes to itself until it stops or is told
to flush, so a copy of the disk read while it runs can miss the newest
lines. While waiting, each look pauses the console over xemu's QMP
monitor (a pause flushes the disk), reads, and lets it run on. Either way
the result comes from the log read after xemu has stopped.

Nothing from Microsoft is used: the BIOS is OXOS's, the hard disk the
xemu dashboard's (MIT), and no MCPX boot ROM is needed with OXOS. Needs,
on the machine (the runner's .env, docs/xemu-boot.md):
  XEMU          the xemu binary
  OXOS_DIR      an OXOS checkout with its BIOS built (build/kernel/release/
                bios.bin); its tests/ folder has the disk and image
                readers this uses (qcow2.py, fatx.py, mkxiso.py)
and Xvfb on PATH (ffmpeg too, for the picture).

usage: xemu_boot.py --xbe default.xbe [--config config.toml] --out DIR
       [--timeout 180] [--memory 64]
(About 25 s to the screen on the test runner, drawn in software OpenGL; the default wait
leaves room for a busy machine.)
Exit status 0 when the game started, 1 when it did not, 2 when the
machine is missing something.
"""
import argparse
import os
import re
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time

# the lines that say the game started: the memory set up and the main loop
# reached (port/xbox/src/xbox_memory.c), then, with no maps, the screen that
# says so drawn (the game's missing maps screen, which logs its text)
STARTED = re.compile(r"^boot: started: ")
READY = re.compile(r"missing maps screen: Maps missing")
# the lines that say the game stopped: the halt screen's reason (an error
# at the immediate priority, errors.c), a failed assert, an exception
# (cseries_windows.c)
HALTED = re.compile(r"EXCEPTION_|### ERROR|assert(ion)? failed", re.IGNORECASE)


def qmp(path, command):
    """One QMP command to the xemu listening on path; True when it answered
    without an error"""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(30)
            s.connect(path)
            reader = s.makefile("r")
            reader.readline()  # the greeting
            for message in ({"execute": "qmp_capabilities"}, {"execute": command}):
                s.sendall((json.dumps(message) + "\n").encode())
                while True:
                    reply = json.loads(reader.readline() or "{}")
                    if "event" not in reply:
                        break
                if "return" not in reply:
                    return False
            return True
    except (OSError, ValueError):
        return False


def fail(message, status=1):
    print(f"xemu_boot: {message}", flush=True)
    sys.exit(status)


def muted(text):
    """config.toml's text with [audio]'s volume at 0"""
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if re.match(r"\s*\[audio\]\s*$", line):
            following = lines[index + 1:]
            for offset, entry in enumerate(following):
                if re.match(r"\s*\[", entry):
                    break
                if re.match(r"\s*#?\s*volume\s*=", entry):
                    lines[index + 1 + offset] = "volume = 0\n"
                    return "".join(lines)
            lines.insert(index + 1, "volume = 0\n")
            return "".join(lines)
    tail = "" if not text or text.endswith("\n") else "\n"
    return text + tail + "\n[audio]\nvolume = 0\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xbe", required=True)
    ap.add_argument("--config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=180.0, help="seconds to wait for the missing maps screen")
    ap.add_argument("--memory", default="64", choices=("64", "128"))
    ap.add_argument("--xemu", default=os.environ.get("XEMU", ""))
    ap.add_argument("--oxos", default=os.environ.get("OXOS_DIR", ""))
    a = ap.parse_args()

    bios = os.path.join(a.oxos, "build", "kernel", "release", "bios.bin")
    dashboard = os.path.join(a.oxos, "third_party", "xemu_dashboard", "xemu_dashboard.qcow2")
    for what, path in (("XEMU", a.xemu), ("OXOS's BIOS", bios), ("the xemu dashboard's disk", dashboard)):
        if not path or not os.path.isfile(path):
            fail(f"{what} not found ({path or 'not set'})", 2)
    for tool in ("Xvfb",):
        if not shutil.which(tool):
            fail(f"{tool} is not on PATH", 2)
    sys.path.insert(0, os.path.join(a.oxos, "tests"))
    try:
        from qcow2 import Qcow2
        from fatx import FATX
        import mkxiso
    except ImportError as error:
        fail(f"OXOS's tests/ folder: {error}", 2)

    os.makedirs(a.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="xemu-boot-")
    hdd = os.path.join(work, "hdd.qcow2")
    shutil.copyfile(dashboard, hdd)

    # the disc: the XBE and its settings only. Never maps or game files
    tree = {"default.xbe": open(a.xbe, "rb").read()}
    # (muted: the game's audio.volume at 0 and xemu's own output to SDL's
    # dummy driver, as every test copy of the game runs)
    settings = open(a.config, encoding="utf-8").read() if a.config else ""
    tree["config.toml"] = muted(settings).encode()
    iso = os.path.join(work, "game.iso")
    mkxiso.write_image(iso, tree)

    config = os.path.join(work, "xemu.toml")
    with open(config, "w") as file:
        file.write(
            "[general]\nshow_welcome = false\nskip_boot_anim = true\n\n"
            "[display]\nrenderer = 'OPENGL'\n\n"
            f"[sys]\nmem_limit = '{a.memory}'\n\n[sys.files]\nbootrom_path = ''\n"
            f"flashrom_path = '{bios}'\neeprom_path = '{os.path.join(work, 'eeprom.bin')}'\n"
            f"hdd_path = '{hdd}'\ndvd_path = '{iso}'\n")

    # a display of its own: the first free one from :180
    display = None
    for number in range(180, 230):
        if not os.path.exists(f"/tmp/.X11-unix/X{number}") and not os.path.exists(f"/tmp/.X{number}-lock"):
            display = f":{number}"
            break
    if not display:
        fail("no free X display", 2)
    env = dict(os.environ, DISPLAY=display, SDL_AUDIODRIVER="dummy")
    xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1280x960x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    xemu_log = open(os.path.join(a.out, "xemu.log"), "w")
    monitor = os.path.join(work, "qmp.sock")
    xemu = subprocess.Popen([a.xemu, "-config_path", config, "-qmp", f"unix:{monitor},server,nowait"], stdout=xemu_log, stderr=subprocess.STDOUT, env=env)
    print(f"xemu_boot: xemu {xemu.pid} on {display}, up to {a.timeout:.0f} s", flush=True)

    def read_log():
        """debug.txt from the console's E:, read from a copy of the disk (xemu
        may be writing to it)"""
        copy = os.path.join(work, "read.qcow2")
        try:
            shutil.copyfile(hdd, copy)
            drive = FATX(Qcow2(copy), "E")
            found = []

            def walk(first, prefix):
                for entry in drive.listdir(first):
                    name, attributes, cluster = entry[0], entry[1], entry[2]
                    if attributes & 0x10:
                        walk(cluster, prefix + name + "\\")
                    elif name.lower() == "debug.txt" and prefix.upper().startswith("TDATA\\"):
                        found.append(prefix + name)
            walk(None, "")
            return b"".join(drive.read_file(path) or b"" for path in found).decode("latin-1")
        except Exception:  # noqa: BLE001 (a disk caught mid-write: read again later)
            return ""

    def look():
        """debug.txt while xemu runs: paused for the read, so its writes are
        on the disk (without the monitor, what has reached the disk so far)"""
        paused = qmp(monitor, "stop")
        try:
            return read_log()
        finally:
            if paused:
                qmp(monitor, "cont")

    def started(text):
        return READY.search(text) and any(STARTED.search(line) for line in text.splitlines())

    text = ""
    exited = None
    start = time.monotonic()
    try:
        # wait for the screen, or the time limit: what's seen here only ends
        # the wait early; the log read after xemu stops decides
        while time.monotonic() - start <= a.timeout:
            time.sleep(10)
            if xemu.poll() is not None:
                exited = xemu.returncode
                break
            if started(look()):
                # (a few seconds more, for a halt that follows at once)
                time.sleep(10)
                break
        if shutil.which("ffmpeg") and exited is None:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-video_size", "1280x960",
                            "-i", display, "-frames:v", "1", os.path.join(a.out, "screen.png")], env=env)
    finally:
        xemu.terminate()
        try:
            xemu.wait(15)
        except subprocess.TimeoutExpired:
            xemu.kill()
            xemu.wait(15)
        xvfb.terminate()
        xvfb.wait(10)
        # xemu has stopped and written everything: the log that counts
        text = read_log()
        open(os.path.join(a.out, "debug.txt"), "w", encoding="latin-1").write(text)
        shutil.rmtree(work, ignore_errors=True)

    halted = [line for line in text.splitlines() if HALTED.search(line)]
    if halted:
        result = "the game stopped: " + halted[0].strip()
    elif started(text):
        result = ""
    elif exited is not None:
        result = f"xemu exited ({exited}) before the missing maps screen came up"
    else:
        result = f"no missing maps screen in debug.txt after {a.timeout:.0f} s"
    print(f"xemu_boot: debug.txt has {len(text.splitlines())} lines", flush=True)
    for line in text.splitlines()[:40]:
        print("  " + line)
    if result:
        fail(result)
    print("xemu_boot: the game started and showed its missing maps screen", flush=True)


if __name__ == "__main__":
    main()
