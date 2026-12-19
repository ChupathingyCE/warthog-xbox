# The boot check in xemu

Every build on the `xbox-sdk` runner can be booted in
[xemu](https://xemu.app) before it is packaged
(`.github/workflows/build.yml`, step "Boot in xemu"). The check is
`tools/xemu_boot.py`:

1. It writes a disc image that holds only the build's `default.xbe` and
   `config.toml`. No maps and no game files are ever on it.
2. It boots that disc in xemu, headless under its own Xvfb display. The
   BIOS is [OXOS](https://github.com/MrMilenko/oxos)'s open one, and the
   hard disk is a copy of the xemu dashboard's (MIT). Nothing from
   Microsoft is used, and OXOS needs no MCPX boot ROM.
3. It reads the game's `debug.txt` from the virtual hard disk's
   `E:\TDATA\<title>\` folder every 10 seconds, pausing the console over
   xemu's QMP monitor for each read (xemu flushes the disk when paused).
   With no maps, a working build logs `boot: started: ...` when its main
   loop starts, then shows its missing maps screen and logs
   `missing maps screen: Maps missing`. Once both show up, or the time
   runs out, xemu is stopped and the log is read one last time. That last
   read decides: the check passes on both lines with no halt
   (`EXCEPTION_`, an assert, `### ERROR`).
4. It fails if the lines don't come within `--timeout` seconds (180 by
   default), if xemu exits first, or if the game halts. A failed check
   stops the job before the package is uploaded, so the nightly and the
   release publish nothing.

The run's `debug.txt`, a picture of the screen (`screen.png`) and xemu's
log are kept as the `boot-test-<commit>` artifact for 7 days, whether the
check passed or not.

On the runner it takes about 25 seconds to reach the screen, with xemu
drawing through OpenGL in software (Mesa's, under Xvfb).

## Turning it on

The step runs only when the repository variable `XBOX_BOOT_TEST` is
`true` (Settings, Secrets and variables, Actions, Variables). Set up the
runner first, then set the variable. Once it's on, a runner that's
missing anything below fails the build with exit status 2 and a line that
says what is missing.

## What the runner needs

These go on the runner machine, readable by the runner's own user (not
another account's home folder):

- **xemu**, the Linux build (0.8.x; tested with 0.8.139). Its path goes in
  the runner's `.env` as `XEMU`.
- **OXOS**, a checkout with its BIOS built, so that
  `build/kernel/release/bios.bin` exists. The check also uses the
  checkout's `third_party/xemu_dashboard/xemu_dashboard.qcow2` and the
  disk and image readers in its `tests/` folder (`qcow2.py`, `fatx.py`,
  `mkxiso.py`). Build it as its README says. Its path goes in the runner's
  `.env` as `OXOS_DIR`.
- **Xvfb** on `PATH` (Debian: `xvfb`), Mesa's OpenGL (Debian:
  `libgl1-mesa-dri`), and **ffmpeg** for the picture (optional).
- Python 3, which the build already needs.

Then restart the runner's service so it reads the new `.env`.

## Running it by hand

On any Linux machine with the same tools:

```sh
XEMU=/path/to/xemu OXOS_DIR=/path/to/oxos \
  python3 tools/xemu_boot.py --xbe build/xbox/default.xbe --out boot-test
```

`--config` adds a `config.toml` to the disc. `--memory 128` boots with a
development kit's memory.

## Later

Booting to the main menu, loading a map and playing a minute (issue #211)
needs the maps on the disc, so it can't run in CI. The Xbox 360 builds
could get the same check with Xenia.
