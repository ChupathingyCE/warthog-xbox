# Original Xbox

`ninja xbox` builds the game for the console that it was written for:
`build/xbox/default.xbe`. The build uses clang and lld-link as
[OXDK](https://github.com/MrMilenko/OXDK) does, on macOS or Linux. It is the
game only: the platform layer of the other ports (`port/linux`) is not in it,
because the game's Xbox code talks to the Xbox SDK directly.

The game is the `chupathingyce` submodule. Paths on this page under
`source/`, `port/linux/`, `port/include/` and `port/third_party/` are the
game's, in `chupathingyce/`; `port/xbox/` and `tools/` are this
repository's.

`python3 tools/easy_build.py` walks through everything below: it checks the
tools, asks for the files you supply, builds and packages
(`--check` only checks; `docs/building.md` has the options).

## Requirements

- Python, [ninja](https://ninja-build.org/) and LLVM (clang and lld-link).
  On macOS: `brew install llvm lld ninja`. The build looks for LLVM in `LLVM_DIR`
  and then in Homebrew's folder.
- [OXDK](https://github.com/MrMilenko/OXDK) in `~/OXDK` (or give
  `--oxdk DIR`, or set `OXDK_DIR`), with its `cxbe` built. An OXDK whose
  `cxbe` has no `-TITLEID` still builds, but the XBE then keeps `cxbe`'s
  title ID and has no rating or save picture (see "Title ID and saves").
- The Xbox SDK's libraries and headers in OXDK's `xbox/xdk/lib` and
  `xbox/xdk/include`, as the OXDK instructions tell. This repository does not
  supply them. The SDK comes as a Windows installer that installs into
  Microsoft Visual Studio .NET; you must install it (and a Visual Studio that
  it accepts) on a Windows computer or virtual machine, and then copy the
  files. The build was made with the 5933 SDK.
- An Aug 2001 build of the Direct3D library, `d3d8ntpr.lib`. This repository
  does not supply it. Refer to "Direct3D".
- The North American (NTSC) disc's maps. Refer to "Game data".

## Build

```sh
git submodule update --init
python3 chupathingyce/configure.py --console-port port/xbox \
    --xbox-d3d8 /path/to/d3d8ntpr.lib --console-no-debug-asserts --console-players 32
ninja xbox
```

The game's `configure.py` loads this port's `build.py` (`--console-port`)
and records the options, so later runs of ninja keep them. If
OXDK or the Direct3D library is not found, there is no `xbox` target.
The console-wide options: `--release` (assertions are not checked),
`--console-no-debug-asserts` (the release-style build testers get: the
debug decomp's asserts compiled out but for the memory checks),
`--console-players {16,24,32,64}` (the game's default is 16; test builds
are 32) and `--console-debug-tools` (see "Memory");
`--oxdk DIR` names OXDK's checkout. `docs/building.md` lists them all.

## Game data

The game is build 01.01.14.2342, but it plays the maps of the North American
(NTSC) release, 01.10.12.2276, as the other ports and the dedicated servers
do: playing online with them needs the same maps. The maps of the PAL
release (01.01.14.2342) work too, played as the NTSC maps are
(`port/linux/game/pal_tags.c`). Use `maps/*.map` and `maps/loading.tga`
from the disc.

`python3 tools/xbox_package.py --maps DIR --out DIR` lays the build out.
Put the files on the console's hard disk in one folder, for example:

```
E:\Games\Warthog\default.xbe
E:\Games\Warthog\maps\ui.map
E:\Games\Warthog\maps\loading.tga
E:\Games\Warthog\maps\a10.map ...
```

`D:\` is the folder of the XBE when the game runs, and the game writes its
log to `D:\debug.txt`. Saved games and profiles go to the utility drive
(`Z:\`), as on the disc. A normal build is the debug decomp's: an assertion
stops it and shows the error on the screen and in `debug.txt`. A `--release`
build notes it in `debug.txt` and goes on.

`debug.txt` names no network address, so it can be posted: a LAN address
(10.x, 172.16-31.x, 192.168.x and the like) shows as a tag such as
`lan#3fa2c1`, any other as `addr#...`. The tags change every boot, and in
one log the same address always gets the same tag.

## Direct3D

The game compiles against the January 2002 SDK's declarations
(`port/include/xdk`), as the other ports do, and links with a later SDK's
libraries. Direct3D is the exception. Later SDKs renumbered the render
states and texture stage states that the game sets, so the game needs a
Direct3D of its own time. The reconstructed `libs/d3d8` needs the January
SDK's headers, which are not available. The build therefore links
`d3d8ntpr.lib`, the Aug 2001 Direct3D that the kernel's boot animation
used. Its state numbers are the January SDK's, and its device has the
layout that `source/main/d3d_intimacy.cpp` reads. `port/xbox/src/
xbox_support.cpp` supplies the memory functions that the kernel gave it.

## Video modes

The game draws 640x480, as the retail game does, and Direct3D picks the
video mode from the dashboard's settings. That library's table of modes is
the retail game's, row for row, and the game asks for the same back buffer
and flags as the retail game, so the console gets the same modes:

- 480p with the component (HD AV) cable and 480p turned on in the
  dashboard; 480i with anything else. The game never asks for progressive
  itself, so composite and S-Video keep working.
- Widescreen (new and opt-in; the retail game is 4:3 only, and so is this
  one by default, `display.widescreen = "off"`): with Widescreen set in the
  dashboard's video settings and `display.widescreen = "dashboard"`, the
  game asks for the 16:9 mode. The table has it at 480p and
  480i for every cable. The picture is still 640x480; a 16:9 TV stretches
  it to fit. So the game draws the 3D view wider (the same height, more to
  the sides, as a 16:9 desktop does), and lays the HUD, menus and text out
  852 units across, which the stretch turns back into the right shapes.
  The buffers stay the same size: it takes no memory. The stretch costs
  sharpness, though: the HUD and menus are filtered from 852 units into 640
  pixels, and the world gets fewer pixels a degree (#114), which is why 4:3
  is the default. `"off"` keeps the 4:3 picture whatever the dashboard says. `src/xbox_screen.c` is the console's
  side; the game's is `HALO_CONSOLE_ANAMORPHIC_SCREEN`
  (`port/linux/include/halo_console_features.h`).

`debug.txt` says which mode the console got, once the device is made:

```
screen: 480p 60 Hz widescreen (component, NTSC-M), 852 units across
screen: 480i 50 Hz 4:3 (SCART, PAL-I, PAL60 off), 640 units across
```

After the cable comes the console's TV standard (NTSC-M, NTSC-J or PAL-I)
and, on a PAL console, whether PAL60 is on in the dashboard.

To check on a console: set the dashboard's video settings (480p on or off,
Widescreen or Normal), start the game, and read that line. 480p needs the
component cable; with composite it says 480i whatever the dashboard says.

The console doesn't tell the TV that the picture is wide: 480p and 480i look
like a 4:3 picture to it. If the picture keeps black bars at the sides, set
the TV's picture size to stretch it to the whole screen (Wide, Full, 16:9 or
Stretch, by brand). Some older TVs only offer that for some inputs or
modes. With a TV that can't stretch it, keep Normal in the dashboard or
leave `display.widescreen` at `"off"`.

### 60 frames a second

`display.frame_rate = 60` draws 60 frames a second over the game's 30 ticks,
as the H1 Performance Build does (its 60 fps patch is theboy181's). The
default, 30, draws one frame a tick, as the retail game did. At 60:

- the game still ticks at 30, so play and the network are the same;
- on foot in first person the view turns with the stick every frame and
  eases into each tick's place; everything else stays where the tick put
  it. Nothing is blended between ticks the way the PC builds blend every
  object, so it takes no memory;
- a scene that can't hold 60 drops to a steady 30 until it can again
  (the game's own frame rate stabilization), rather than judder.

`debug.txt` says which it got, at what refresh rate, with the flicker filter:

```
screen: 60 frames a second at 60 Hz (display.frame_rate 60), flicker filter 5
```

### PAL consoles (50 Hz)

The retail game, NTSC and PAL, draws 640x480 and asks Direct3D for no
particular refresh rate. A PAL console without PAL60 then runs at 50 Hz
(the TV encoder fits the 480 lines to the PAL picture); with PAL60 on in
the dashboard it runs at 60 Hz. This build does the same.

The retail PAL game also ran a sixth slower than the NTSC one. This build
doesn't: the game ticks 30 times a second on every display, so a PAL
console plays at the same speed as everyone else online. Only the drawing
follows the display:

- `display.frame_rate = 60` draws a frame every refresh: 50 frames a second
  at 50 Hz, with the view eased between ticks as at 60. A busy scene drops
  to 25.
- `display.frame_rate = 30` (the default) draws one frame each tick. 30
  ticks don't divide evenly into 50 refreshes, so each frame waits for the
  first refresh after its tick: 2, 2 and 1 refreshes in turn. Every tick is
  shown, a little unevenly; 60 is smoother at 50 Hz.
- With PAL60 on, everything is as on an NTSC console.

```
screen: 50 frames a second at 50 Hz (display.frame_rate 60), flicker filter 5
```

PAL testers: please send `debug.txt` with these two lines, and say whether
turning looks smooth at both settings.

`display.flicker_filter` (0 to 5) is how much an interlaced (480i) picture
is softened against flicker. The retail game used 5. The H1 Performance
Build uses 1: sharper, with more flicker. It does nothing at 480p.

## Title ID and saves

The XBE's certificate gives Warthog its own title ID, `0x43480001`, so its
saves are in `E:\UDATA\43480001` and its cache has a Z: partition of its
own. Builds before 0.9.1 had `cxbe`'s default, `0xFFFF0002`, which every
homebrew that keeps the default shares. That old ID is listed as an
alternate title ID, and at the first start the game copies its own saves
(folders with `blam.sav` or `blam.lst`) from `E:\UDATA\ffff0002` to the new
folder. It never copies over a save that's already there and never changes
the old folder. `debug.txt` lists each one ("saves: copied ..."). A save is
copied whole or not at all: `T:\saves_copying.dat` names the one being
copied, so if the power goes in the middle the half copy is removed and
copied again at the next start, and `SaveMeta.xbx` goes last, so a half
copy is never listed as a save. `T:\saves_moved.dat` marks the copy as
done, so a save deleted later stays deleted, as long as the game's own data
(`E:\TDATA\43480001`) is kept; clearing it copies the old saves once more.
The retail game's ID, `0x4D530004`, is never used: its saves and cache stay
its own. No retail game uses the publisher code "CH" (checked against
xboxdevwiki's publisher list and xemu's title database).

What players see after the update:
- The dashboard's Memory screen lists Warthog's new entry, "Warthog" (with
  the helmet picture), beside the old one, "Halo" (cxbe's ID, shared with
  other homebrew). The old one can be deleted once the profiles show up in
  the game.
- The first start rebuilds the Z: cache (Warthog has a partition of its
  own now), so the first map loads take longer, once.

The certificate names the game "Warthog" for the dashboard, and carries
the retail game's rating, M, so the dashboard's parental control can block
the game as it did retail Halo.
The dashboard shows Warthog's own pictures (the ChupathingyCE helmet):
`port/xbox/art/TitleImage.xbx` and `SaveImage.xbx`, made from the PNGs
beside them by `tools/xbox_images.py`. They aren't loaded with the game,
so they cost no memory.

## Differences from the SDK

`port/xbox/include/halo_xbox_prefix.h` is included before each game unit.
The files in `port/xbox/src` supply what the later SDK does not:

- `xbox_dsound.c`: the January SDK gave a voice's mix bins as a mask. Later
  SDKs take a list. The file translates the game's calls, and downloads the
  game's own effects image (reverb and crosstalk), so the Xbox build has the
  original reverb.
- `xbox_d3dx.c`: the four D3DX functions that the game calls. The SDK's
  D3DX library needs the SDK's own Direct3D.
- `xbox_support.cpp`: `fast_ftol_C` (not yet in the reconstruction), and
  the debug monitor's module functions. A title that imports `xbdm.dll`
  does not start on a retail console, so the game finds no modules.
- `xbox_winsock_hooks.c`: the game's 12-byte `XNADDR` (the 2002 SDK's, and
  the wire's) to and from the 5933 SDK's 36-byte one, and
  `XNetStartupParams` at the 5933 library's 12 bytes (`port/include/xdk`).
  The other SDK structures the game hands the libraries have the same
  layout in both; `XNetGetConfigStatus`'s is in no header, so the game's
  copy has room to spare.
- `xbox_sdk_layout.c` (with `port/xbox/game/xbox_sdk_layout.c` and
  `port/xbox/include/xbox_sdk_layout.h`): the size and field offsets of
  each of those structures, checked at build time against both sets of
  headers. A header change that moves a field stops the build.

`tools/xbox_sources.py` makes the pooled globals and the Bink stub from the
Linux port's files. `port/linux/game/msvc_comdat.c` supplies the header
inline functions that units call through a prototype.

## The game list

At the start, once the network is up, a thread of the game's own gets the
game list from `https://stats.chupathingy.org/v1/console/games`, over the
game's console HTTPS client (`src/xbox_https.c`, the site's key pinned). If
the site cannot be reached over HTTPS, it asks `http://warthog.milenko.org`
over plain HTTP instead. If the site's pin or name is refused, the fetch
ends there: no list is taken, ONLINE GAMES says so, and the next refresh
asks over HTTPS again. A console that plays Custom Edition maps also asks the desktop
list over HTTPS for its Custom Edition games. The game logs the list, to the debug monitor as
`halo: game list:` lines and to `debug.txt` as `game list:` lines. Nothing
waits on it. Multiplayer's ONLINE GAMES shows it (`game/xbox_browser_screen.c`).

- `src/xbox_game_list_fetch.c`: the plain HTTP fallback, HTTP/1.0 over XNet's Winsock. The host is
  looked up with `XNetDnsLookup`; if it does not resolve,
  `console.game_list_server` names another: a host or an IPv4 address, `:port` optional
  (the request still says `Host: warthog.milenko.org` for an address).
  The response is read to the server's close or its Content-Length, at
  most 64 KB, each wait bounded (15 seconds in all); three tries.
- `src/xbox_game_list_parse.c`: the response (status line, headers, body)
  and the list, with a bound on every read: lines of 1,024 bytes (headers)
  and 255 (the list), 64 headers, 64 games, each field its size; anything
  cut short is an error. The format is the site's list for consoles (format 1).
- `src/xbox_game_list.c`: the thread and the logging. No address is logged.
- `tests/run.sh`: the parsers on the host under AddressSanitizer and
  UndefinedBehaviorSanitizer (known inputs, every truncation, a mutation
  fuzzer), `--fuzz SECONDS` with libFuzzer, `--fetch` the real list over
  the host's sockets.

XNet speaks only to other consoles unless it starts insecure, so the list,
like play with the PCs, needs `console.bypass_security = true`. That is the
default: the open mode runs only on a modded console, and so does the whole
build. `false` in `config.toml` turns internet play off
(`src/xbox_config.c` then sets `network.online` to false).

## config.toml

The console's settings are in `D:\config.toml`, beside `default.xbe`: the
desktop builds' file (`port/linux/src/port_config.c`, its TOML parser and
its table of settings), with the settings marked for the console
(`_platform_xbox`) and no environment variables. On the first start
without it the game writes it with every console setting commented out at
its default, each with its help; a setting is chosen by taking out its
`# ` and changing the value. The file is read when the game starts.
`src/xbox_config.c` is the console's side (`xbox_config.h`), and
`tools/xbox_package.py` writes the file with `console.bypass_security`
(`true`, the default, so the line is only there to be easy to find, or
`false` with `--secure`) and `console.game_list_server` with
`--game-list-server`.

Every setting the console reads, with its default, is in
[docs/settings.md](../../docs/settings.md). This section covers how the
console's side works.

The desktop builds' settings marked for the console apply too. A wider
field of view draws more of the map each frame: on a stock console, keep
the Xbox's 70 if a busy map slows down. `FEATURES.md` lists the desktop's
features and where each stands on the console. Another setting the shared
code reads is empty, 0 or false on the console, as before it had the file.

### Link Profile

Optional. Online Games' Start opens DELTA PROFILE. A asks for a code: the screen shows it (XXXX-XXXX) and its QR code; enter it at stats.chupathingy.org/connect, signed in on a phone or computer, then press A on the console to confirm. The console makes its own key for this the first time (`D:\delta_device.key`, next to `config.toml`; it never leaves the console, and the requests go to the site over HTTPS: the game's `port/console/link`, docs/delta.md "Link Profile on a console"). Once linked it keeps the handle in `D:\delta_link.txt`, shows the profile's name and clan tag, and Delta Peer's PROFILE carries its ID, so its games count toward the profile. Unlink it on the site's profile page. Keep `delta_device.key` to yourself: a copy of it plays as your console. An identity file (below) still works and wins when present.

### Player identity

Optional. A copy is anonymous unless its player links it (above) or puts their identity file at `D:\game_list_player.key` (by FTP, next to `config.toml`): the file the site's profile page exports, the same 32-byte player key a desktop copy keeps in `game_list_player.key`, either as the raw bytes or as 64 hex digits (use the hex form if you transfer in ASCII mode). The console never makes a key, and sends it only with a game's report, over HTTPS to the site (below), as a desktop copy does. It works out the public player ID (the first 16 bytes of the SHA-256 of `halo-ce-universal player id\n` and the key) and wipes the key. On a console the file being there is the consent (`network.share_profile` is a desktop setting): Delta Peer's HELLO adds the `profile` capability and PROFILE carries the ID. Once per boot, after the first online game has ended, the console also makes a signed platform claim over plain HTTP to the site (`GET /v1/claim_challenge`, then `POST /v1/claim_signed`, `xbox_claim.c`): it signs the site's one-time challenge with the Ed25519 key derived from the player key (the desktop builds' moderator key), so the key itself is never sent; a failure is one line in `debug.txt`, with no retry. Neither the key, the signature nor the ID is written to `debug.txt`. Without the file or a link nothing is shown and nothing is sent. The file is the player's identity: it must not be shared.

### Reports of joined games

When an online game the console joined from Online Games ends, it sends the game's report to the site (`POST /v1/client_report` over HTTPS to stats.chupathingy.org, the site's key pinned; `src/xbox_reports.c` over the game's `port/console/reports`), so the game shows on the player's service record. It is the desktop's report: the player's own line in full, everyone else's as the scoreboard's numbers, no addresses. The site keeps games with 2 or more players at the end that lasted 60 seconds or more. With the identity file the report carries its key, as a desktop copy's does; a linked console signs it with its own device key over a one-time challenge instead. A console with neither sends nothing. `network.report_joined_games = false` in `D:\config.toml` turns reports off. The report needs about 128 KB for a few seconds after the game (the HTTPS thread's stack and the report), and is skipped, with a line in `debug.txt`, when less than that and 256 KB more are free.

### The audio probe

In a build with the developer tools (`--console-debug-tools`),
`debug.audio_probe` (in `[debug]`) runs the audio probe
(`port/linux/game/audio_probe.c`; a build without them leaves the probe and
its two settings out): a probe file's path, such as
`'D:\audio_probe\retail_maps.txt'` (`tools/audio_probes`). The game plays
the file's sounds at its spots and records what the console's audio hardware
plays, its final mix read back from the AC'97 controller's output
(`src/xbox_audio_capture.c`), as WAVE files beside the probe file, for
`tools/audio_probe_compare.py`; then it goes back to the main menu. Empty
(the default): none of it runs.
`debug.audio_capture_seconds` records real play instead: that many seconds of
each game (solo, system link or online) once the player has a unit, as
`D:\audio_probe\capture-<map>-<n>-xbox-final.wav` with `-events.txt` (the
player's position each second, and every sound a channel starts, with its
type, gain, obstruction and occlusion). The folder must be there. 0 (the
default): none.

### The old switch files

Use `config.toml` for every setting. The switch files that came before it
are no longer read, as the retail game read none: `bypass_security.txt`,
`memory_64.txt`, `large_caches.txt` and `trace.txt` (an empty file turned
the setting on), and `join.txt` and `game_list.txt` (one line, used when
the setting was empty). A build configured with `--xbox-old-flag-files`
still reads them, each logged as deprecated in `debug.txt` ("D:\trace.txt
is deprecated, use console.trace in config.toml"), except `memory_64.txt`
and `large_caches.txt`, whose settings are retired.

## Memory

`src/xbox_memory.c` reads the console's memory at the start
(`GlobalMemoryStatus`, else the kernel's `MmQueryStatistics`) and logs it
with its class: 64 MB (a stock Xbox), 128 MB (a devkit, or the common
upgrade) or 256 MB (the bigger mods). The XBE does not limit itself to 64 MB
(`cxbe -LIMIT64MB:no`), so a console whose kernel knows the upper 64 MB
reports it; `tools/xbox_package.py --devkit-64mb` sets the flag that
limits a devkit again.

64 MB is the baseline: every feature must run on a stock console. A
console of 128 MB or more gets extras, decided once at the start, before
anything is allocated:

| | 64 MB class | 128 MB class (256 MB) |
|---|---|---|
| texture cache | 22 MB, the Xbox's (down to 19 MB if the console is short) | 44 MB asked (64 MB), what fits below 64 MB made: about 24 MB |
| sound cache | 4 MB, 512 sounds | 8 MB, 1024 sounds |
| dynamic triangles a frame | 32768 (192 KB index buffer) | 65536 (384 KB) |
| transparent geometry groups a frame | 384 | 1024 (100 KB more heap) |
| network connection queues | 64 KB reliable, 32 KB unreliable, 16 KB a joined machine (16 players) | four times (the desktop builds': 256 KB, 128 KB), 32 KB a machine |

The texture cache, like every block the graphics chip reads, must be one
piece of memory, and the kernel makes those only below 64 MB, even on a
128 MB console. The game state and the tag cache sit there too, at the
Xbox's own addresses (25 MB), so the texture cache gets what is left after
them, the screen effect's target, the sound cache and Direct3D: about 24 MB
on a 128 MB console (test-20261126), not 44. `debug.txt` says so: `boot:
memory: texture cache 45056 KB does not fit below 64 MB, where it must be in
one piece (the largest free piece there: 37056 KB, 12288 KB of it kept for
what is made after): 24768 KB`. The heap and the rest take pages anywhere,
and most of the upper 64 MB stays free.
The 64 MB class's sizes are the ones it had before the classes (the image
grows by 40 bytes). Only what is drawn, heard and buffered on the console
changes: the game's limits (players, machines, objects, particles, the game
state) and what goes on the wire stay the Xbox's on every console, so all
of them, and the PCs, play the same game (a bigger game state needs more
than a bigger console). The high-res text is
not among the extras: the Xbox build leaves it out (it draws the maps' own
fonts, as retail did).

`debug.txt` says which class the game uses, once, at the start:
`boot: memory: 128 MB console, extras on: texture cache 45056 KB, sound
cache 8192 KB, and larger render buffers and network queues`, or
`boot: memory: 64 MB console, extras off: the Xbox's sizes`, or, on a
bigger console held to the baseline, `boot: memory: 128 MB console held to
64 MB by console.memory_class, extras off` (or `by the XBE's 64 MB flag`).

`console.memory_class` in `config.toml` chooses: `"auto"` (the default) is
the console's own class; `"64"` holds any console to the 64 MB class, for a
test of the baseline on a bigger console or if an extra misbehaves.
`console.large_caches`, which raised the texture cache on request, is
retired: the class does it. An older `config.toml` that has it still loads,
and the game takes its lines out.

For code: `console_memory_extras()` (port/linux/include/halo_console_memory.h,
console-neutral, answered here by `src/xbox_memory.c`) says whether this
console has the extras; `HALO_CONSOLE_MEMORY_EXTRAS(baseline, extras)` picks
a size by it (the baseline on every build that has no class). A heavy
feature that only a bigger console can carry checks it at its start; one
that should tell the player calls `xbox_memory_require`, a message at the
main menu, and the game goes on without it. Another console port answers
the same two calls with its own classes (an Xbox 360 has 512 MB) and
defines `HALO_CONSOLE_MEMORY_CLASS`. `xbox_memory_delta_class` is Delta
Peer's platform key's `memory_class` (log2 of the megabytes: 6, 7 or 8).

The network tables hold 16 players (`HALO_CONSOLE_PLAYERS`, as the Xbox's;
`configure.py --console-players`, console-neutral like `--console-debug-tools`): the
players, the machines (one more, for a dedicated host) and the internet tunnel's peers. A host's game with
more machines or players is left as a full game, never overflowed. A build
of more than 16 (`configure.py --console-players 32`, the test builds) says
so on screen when the main menu comes up ("Test build: up to 32 players").

A stock 64 MB console has about what the Xbox game had: its caches (game
state, tags, textures, sound: 51 MB) are the Xbox's, so the image and the
heap must stay near the Xbox game's. The debug build the port comes from
kept debug records the console does not (the AI's per-actor debug records
and path copies, 10 MB of heap; the profiler's 256-frame history; the
oversized surface bit vector); the map checks are left out of the build
(`HALO_CONSOLE_NO_TAG_VALIDATE`: the console loads maps unchecked, as the
Xbox game did). If what is free at the start still
cannot hold the Xbox's 22 MB texture cache, what Direct3D and the heap take
before the main loop (up to 7,741 KB measured on the devkit, 7,744 KB
assumed) and a reserve of 1,536 KB, the cache is made smaller, down to 19 MB (the attract movie
borrows 16 MB of it), rather than the start failing. Below 22 MB it grows a
megabyte at a time only while the reserve is still expected free at the
main loop (`_main_loop_reserve`, xbox_memory.c), so memory the build saves
stays free for the menus and joins instead of going to textures; the
`boot: memory: texture cache` line gives the expected free memory with the
cache made and with a step more.

Every step of the start is in `debug.txt` before the game's own log opens
(`boot:` lines, the file closed after each): the memory and the class, the
image's size, each cache as it is made, the first Direct3D device, each heap
allocation of 256 KB or more and any that fails, and the free memory at the
main loop; later, `memory: N KB free (a new low)` as a map loads or a match
peaks.

The target is a stock 64 MB console; 128 MB (a devkit, the common upgrade)
only makes it smoother. To test the 64 MB path on a 128 MB console, set
`console.memory_class = "64"` (any console: the sizes are the baseline's,
though the memory free is still a 128 MB console's), or, on a devkit, package
with `tools/xbox_package.py --devkit-64mb`: it sets `XINIT_LIMIT_DEVKIT_MEMORY`
in the XBE's init flags (`0x4`, in the header at `0x124`; `cxbe`'s `Xbe.h`
has them), and the devkit's kernel gives the game 64 MB, as a stock console
has. A stock console ignores the flag. (`console.simulate_64mb`, which tried
to hold the memory above 64 MB from inside the game, cannot take a devkit's
upper 64 MB and starved the debug kernel; it was replaced by the flag and is
retired.)

The build leaves out every function nothing calls (each is compiled in a
section of its own, `-ffunction-sections`, and linked with `/opt:ref`):
about 1,400 of the debug decomp's, 240 KB. The platform code that runs only
at the start or at a join (the settings, the tunnel's keys and signatures,
the game list, the claim) is built for size (`-Os`), another 120 KB. The
game's own code keeps `-O2` and its EBP frames, which the crash reports
follow, but for the functions that call no other.

The main thread's stack is the XBE's 512 KB (the retail game's size),
and the console commits all of it. `debug.txt` says how much of it the game
has used: a `stack:` line at the start and one each time the deepest grows
by 16 KB (`src/xbox_stack.c`). Some of the debug decomp's AI functions keep
80 to 160 KB of arrays on the stack. The deepest seen so far is 279 KB, in a
campaign mission.

The debug decomp's developer tools are not in the console's build unless
it is configured with `--console-debug-tools` (`HALO_CONSOLE_DEBUG_TOOLS`): the
profiler, the AI debug displays, the render and collision debug, the stack
walker, the texture cache listing, libtiff and the bitmap tools. Their code
is kept, not removed, and what the game calls in them is a stub in the
console's build; a console command or script that reaches one prints
"not in this build". About 0.9 MB of the image. The collision log, which
counted and timed every collision test for one of those displays, counts
nothing without them.

## Bots

A build configured with `--xbox-bots` has the game's multiplayer bots
(`port/common/modes/mpbots/game`, and the map navigation they search over,
`port/linux/game/ai_nav.c`) for a host: `mpbots.count` in `config.toml`
(0 to 15) adds them to a split screen or system link game the console
hosts, as on the desktop. A console that joins a game sees bots as
ordinary players; nothing on the wire changes.

The bots take no memory until a host needs them. Their code, constants and
tables are in two XBE sections of their own, `XBOTS` (188 KB) and `XBOTSB`
(192 KB of zeros), that the console doesn't load at boot
(`tools/xbox_rename_sections.py` names their units' sections,
`tools/xbox_bots_sections.py` clears the sections' preload flag after cxbe
and checks that only the bots' own code is in them). `game/xbox_bots.c`
loads them with the kernel's `XeLoadSection` when the console hosts a
game and `mpbots.count` is above 0, if it has the room (the sections and
1 MB more free, for the path search and the map's navigation), and lets
them go with `XeUnloadSection` when no game is hosted or played. A stock
64 MB console of a 32 player build hasn't the room: it hosts without bots
and `debug.txt` says so. A 128 MB console has. The game's five calls
into the bots go through it and do nothing while the sections are out. The
rest of the build grows by about 4 KB.

The bots' path searches run in the tick: the console makes no helper
thread (`include/bots/pthread.h`).

## XLink Kai

At the start `debug.txt` says whether the console's address is XLink
Kai's for its MAC: yes or no. Kai's address itself (`10.252.EE.FF`, mask
`255.255.0.0`, from the MAC's last two bytes) is logged only with
`console.trace`. [docs/xlink.md](../../docs/xlink.md) says how to set it
in the dashboard.

## Status

The build boots to the menus at a steady 30 fps on a development kit and on
modified retail consoles, gets its address by DHCP, shows the game list
(ONLINE GAMES) and joins [D] dedicated servers and PC hosts through the PCs'
tunnel. It targets a stock 64 MB console (first matches played on October 18);
128 MB only adds extras (see "Memory"). Music and the campaign's effects
play. The game is on wire `chupa-44a`: it joins hosts of network versions 11
through 44 (OpenCE's current one), the range the signed legacy table gives.
Custom Edition maps play on a 128 MB console and, experimentally, on a
64 MB one (`docs/custom-edition.md`).
Network co-op plays on the console, 4 players at most (`game/xbox_coop.c`):
Multiplayer > ONLINE CO-OP hosts a campaign level, and System Link and ONLINE
GAMES list co-op games with room for the console. A co-op game that grows
past 4 players is left with a message. A game the console hosts with
internet play on, a multiplayer game from System Link or a co-op game, is
announced to the game list (`src/xbox_host_list.c`:
`POST /v1/announce` over HTTPS, as a desktop host's `browser.c` does, every
45 seconds and soon after a change, and `/v1/withdraw` at its end), each
request on a short-lived thread of 128 KB started only with 256 KB more
free; `network.list_hosted_games = false` keeps it off. Its lobby's status
line says who can join while it waits for players
(`game/xbox_host_status.c`, the game's `HALO_CONSOLE_HOST_STATUS`). A
listed game takes 8 players at most, the host and 7
(`HALO_CONSOLE_ONLINE_HOST_PLAYERS`, a co-op game 4); one for System Link
alone takes 16. Known:

- There is no Bink video (the movies are skipped).
- The loading screen doesn't animate: the desktop's `loading_screen_step_due()`
  is a stub that always says no on the Xbox (`game/xbox_desktop_stubs.c`).
- The netcode is the PC builds' (distributed). The console joins a PC
  host's game as a client: it folds the PCs' 128-slot game settings record
  and Slayer's state into its slots (16, or 32 in the test builds), and leaves a game that grows past
  them as a full one. It joins an
  internet game by its invite from ONLINE GAMES (A on a listed game, Y for
  the invite in `console.join`), through the desktop builds' tunnel
  (`port/linux/src/p2p*.c`, built as they are; `src/xbox_p2p.c` and
  `src/xbox_winsock_hooks.c` are its platform), with
  `console.bypass_security` (on by default). On a LAN it finds a PC host in System Link, or joins the host
  whose IPv4 address is in `console.join` (`src/xbox_direct_join.c`). It
  does not yet host the PCs, and its object array (2,048) is the Xbox's:
  `debug.txt` logs how high a PC host's object indices go ("cross-play:"
  lines).
- The menus are the Xbox's; the PC menus are not built.
- Campaign and multiplayer levels are still being tested.
