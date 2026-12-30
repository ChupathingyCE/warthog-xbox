<p align="center"><img src="docs/icon-160.png" width="120" alt=""></p>

<h1 align="center">Warthog</h1>

<p align="center"><b>Chupathingy on the original Xbox.</b></p>

<p align="center">
<a href="https://github.com/ChupathingyCE/warthog-xbox/releases">Get the test build</a> ·
<a href="https://stats.chupathingy.org">Games online now</a> ·
<a href="https://github.com/ChupathingyCE/chupathingyce">The game</a> ·
<a href="https://chupathingy.org">chupathingy.org</a>
</p>

Play Chupathingy on the console Halo was made for. A softmodded or modded
original Xbox joins the same online games as PCs, Macs, phones and other
consoles. Open **Multiplayer > Online Games** and pick a game. System Link
works too.

It runs on a stock 64 MB console. A console with 128 MB gets a little more
room, and the game plays the same either way.

**Status: test builds.** Get the newest one from
[Releases](https://github.com/ChupathingyCE/warthog-xbox/releases). You can
also build it yourself (below).

You need your own copy of Halo. No game files or SDK files are included.

This repository holds the original Xbox port. The game itself is the
`chupathingyce` submodule. The other consoles have their own repositories:
[warthog-360](https://github.com/ChupathingyCE/warthog-360),
[warthog-wiiu](https://github.com/ChupathingyCE/warthog-wiiu),
[warthog-switch](https://github.com/ChupathingyCE/warthog-switch) and
[warthog-ps3](https://github.com/ChupathingyCE/warthog-ps3).

## What you need

- **A console that runs your own code.** A softmodded or hardmodded
  original Xbox, or a development kit. xemu works for testing.
- **Your own Halo disc's maps.** Use the North American (NTSC) maps,
  01.10.12.2276, as every Chupathingy build and server does. The PAL disc's
  maps work too. Warthog never provides maps, disc images or other game
  data, and never links to them. Don't share yours.
- **A way to copy files to the console**, such as your dashboard's FTP.
- **To build it yourself** (below): a Mac or Linux computer, your own copy
  of the Xbox SDK, and your own Aug 2001 `d3d8ntpr.lib`.

## Install

The first time:

1. Download the newest test build from
   [Releases](https://github.com/ChupathingyCE/warthog-xbox/releases) and
   unzip it.
2. Copy its `Warthog` folder to the console's hard disk, for example as
   `E:\Games\Warthog\`. It has `default.xbe` and a `config.toml`.
3. Copy the `maps` folder from your own Halo disc into the same folder, so
   you have `E:\Games\Warthog\maps\ui.map` and the rest.
4. Start `default.xbe` from your dashboard.

Internet play is on by default: Online Games, hosting online and playing
with PCs work without editing `config.toml`. It uses XNet's open mode
(`console.bypass_security`), which only a modded console runs, as it does
the rest of this build. To keep to System Link between Xboxes, turn it off:

```toml
[console]
bypass_security = false
```

To update, keep a copy of your old `default.xbe`, then replace it with the
new one. Keep `config.toml` and your maps.

If you build it yourself, `tools/xbox_package.py` makes the whole folder
for you, `config.toml` included (see "Building it yourself").

## What works

- **Online Games:** lists the games online and joins them, dedicated
  servers too. It joins OpenCE's current servers (network version 44) and
  older ones.
- **System Link** with PCs and consoles on your network.
- **Up to 32 players** when you join a game, and up to 16 when you host
  (8 when the game is listed online, 4 in co-op).
- **Link your Delta profile:** on Online Games, press **Start**, then **A**
  for a code. Enter the code at stats.chupathingy.org/connect, signed in on
  your phone or computer, then press **A** on the console. The games you
  join then count on your service record. After each online game you
  join, the console also claims its own line for the linked profile (or
  the identity file's), so the game shows on your profile even when its
  report didn't go out.
- **Maps:** the retail maps, the Halo CE+ map pack, and Halo PC's Custom
  Edition maps ([below](#custom-edition-maps)).
- **Map Browser:** **Multiplayer > MAP BROWSER** downloads Custom Edition
  maps, and Online Games offers a missing map when you join.
- **Split screen** and the campaign, as on the disc. When you join a game
  in progress, the host waits 5 seconds for your other controllers. Press
  **A** on them right away. The host needs a current build for this.
- **Chat:** quick lines on the controller, and a USB keyboard
  ([below](#chat-and-keyboard)).
- **Sound:** the original Xbox reverb.
- **480p** follows the dashboard's video settings. **Widescreen** is
  opt-in: since the late-November test builds the game is 4:3 by default,
  as the retail game was, because the stretched widescreen picture is
  softer. Set `display.widescreen = "dashboard"` to follow the dashboard's
  Widescreen setting. If you set it yourself before, you keep it.
- **60 frames a second** as a setting (`display.frame_rate = 60`). It is
  new and still being tested. The game still runs 30 ticks a second, so it
  plays the same online.

## Known issues

- **No movies.** The intro and other Bink videos are skipped.
- **The loading screen doesn't animate.**
- **Hosting online is new.** With internet play on (the default), a
  multiplayer game you host from System Link is also listed online, so
  players can join it from Online Games. A listed game takes 8 players at
  most (the host and 7). `network.list_hosted_games = false` keeps your
  games off the list and at 16 players, for System Link alone. While you
  wait for players, the lobby says whether the game is listed, or why it's
  System Link only. The console has no UPnP, and needs none: it reaches
  players by hole punching, with no relay, so two players who are both
  behind strict routers may not reach each other. It still needs testing on a console.
- **Network co-op is new and capped at 4 players.** Host it from
  Multiplayer > ONLINE CO-OP, or join a co-op game from System Link or
  ONLINE GAMES. The console hosts 4 players at most, and leaves a co-op game
  that grows past 4. With internet play on (the default) a co-op game you
  host is also listed online, so players can join it from Online Games;
  `network.list_hosted_games = false` keeps it off the list. While you wait
  for players, the lobby says whether it's listed, or why it's System Link
  only. It still needs testing on a stock 64 MB console.
- **Widescreen is opt-in.** The game is 4:3 by default, as the retail game
  was: that is the sharpest picture. For widescreen, set
  `display.widescreen = "dashboard"` in `config.toml` and Widescreen in the
  dashboard. The HUD and menus are then stretched to fit, a little softer.
  The console doesn't tell the TV that the picture is wide: if you see black
  bars at the sides, set the TV's picture size to Wide, Full, 16:9 or
  Stretch.
- **Zoom frame rate.** Sniper and pistol zoom drop to about 20 fps.
- **First load of a map** after the console starts takes longer than
  later loads.
- **Max players.** A game that grows past 32 players is left, as a full
  one is.
- **Custom Edition maps on a stock 64 MB console are experimental.** A map
  too large for its memory is refused with a message. Their HUD button
  icons are missing.
- **HaloMD maps** aren't played on the console.

## Troubleshooting

- **The game doesn't reach the menus.** Check that the `maps` folder, with
  `ui.map` in it, is next to `default.xbe`. Then send `debug.txt` (below).
- **Online Games says "Online play needs console.bypass_security."** Your
  `config.toml` turns internet play off with `bypass_security = false`
  under `[console]`. Set it to `true`, or remove the line.
- **"Could not reach the game list."** Check the dashboard's network
  settings. If your DNS can't find the list, set `console.game_list_server`
  ([docs/settings.md](docs/settings.md)).
- **A game says its map is missing.** A Custom Edition map is offered for
  download. A Halo CE+ map needs the pack in `maps_cex`
  ([below](#xbox-map-packs-halo-ce)).
- **A Custom Edition map is refused.** On a stock 64 MB console, large maps
  don't fit. Check that `bitmaps.map`, `sounds.map` and `loc.map` are in
  `maps_ce` too.
- **Black bars at the sides in widescreen.** See "Known issues" above.
- **Choppy at 60 frames a second.** Set `display.frame_rate = 30`.

## Reporting problems

1. Right after the problem, copy `debug.txt` from the game's folder (it's
   `D:\debug.txt` to the game) to your computer.
2. Send it at [dump.chupathingy.org](https://dump.chupathingy.org), with
   "Original Xbox" as the platform. You get a reference code.
3. Tell us in #warthog-support on the
   [Discord](https://discord.gg/chupathingy) what you were doing, and give
   the code.

For a join that fails, set `trace = true` under `[console]` in
`config.toml` first. It adds the network's steps to `debug.txt`, without
anyone's address.

## Settings on the console

The settings are in `config.toml`, next to `default.xbe`. The game calls
that folder `D:\`. If there's no `config.toml`, the first start writes one
with every setting, commented out at its default. Remove the `# ` in front
of one, change its value and restart the game. Edit it over FTP, or on your
computer before you copy the folder.

```toml
[console]
trace = true

[display]
frame_rate = 60
```

The ones players use most:

| Setting | What it does |
| --- | --- |
| `console.bypass_security` | `true`, the default, turns internet play on: Online Games, hosting online and playing with PCs. It needs a modded console, as the whole build does. `false` keeps to System Link between Xboxes. |
| `display.widescreen` | `"off"`, the default, keeps the 4:3 picture, as the original game did. `"dashboard"` turns widescreen on when the dashboard has Widescreen set. |
| `display.frame_rate` | `60` turns the view every frame. `30`, the default, draws as the original game did. |
| `display.flicker_filter` | From 0 to 5. Lower is sharper on a 480i TV, with more flicker. The default is 5. |
| `display.field_of_view` | From 50 to 120. The default is 70. |
| `network.report_joined_games` | `false` keeps your games off your service record, and sends no claims. |
| `console.trace` | `true` adds a join's network steps to `debug.txt`, for a bug report. |

[docs/settings.md](docs/settings.md) lists every setting the console reads.
[port/xbox/FEATURES.md](port/xbox/FEATURES.md) shows which PC features the
console has.

### Presets (`display.preset`)

`display.preset` sets how the game looks and what it costs to draw, all at
once. The original Xbox starts at `"xbox"`, the original game's look.
`"chupathingy"` adds the panel behind the scoreboard. `"performance"` keeps
the Xbox look and draws below the Xbox's own:

- No decals, shadows only close up, and, outside online games, 2 dynamic
  lights with 1 with shine, 512 particles with every other loose one drawn,
  and no grass, rain or snow.
- Frames still wait for the TV (`present_mode` stays `"vblank"`): with
  `"adaptive"` the Xbox held frames for seconds when joining online games.
- Contrails and lens flares are always drawn, and no preset leaves out
  players, AI, vehicles, shots or grenades.
- Online, nobody sees less than the Xbox shows them: the lights stay at 8
  and 2 with shine, the particles at 1024, the grass and weather stay, and
  the small-object cut leaves out only debris.
- No preset changes the game tick. In big games (more than about 24
  players) the tick is most of what holds the console back, so a preset
  helps the drawing's share only.
- Any key you set yourself wins over the preset. `debug.txt` has a
  `tuning:` line at start and at each map with every value, and every 10
  seconds a `tuning: did` line with what the knobs left out.

Until v0.9.3 this was `display.look` and `tuning.preset`. A `config.toml`
that has them is changed once: `look` becomes `preset`, and
`tuning.preset = "potato"` becomes `preset = "performance"`, every value
staying what it was. `"lan-party"` and `"retail"` are taken out, and the
knobs `"lan-party"` set go back to the preset's.

Every knob, made from the game's code (`tools/tuning_table.py --xbox` in
the game):

<!-- tuning table: made by tools/tuning_table.py, don't edit by hand -->

| Setting | Default and range | performance sets | What it costs or saves |
| --- | --- | --- | --- |
| `display.dynamic_light_limit` | `8`; 0 to 128 (0: no limit) | `2` | Drawing. Each dynamic light redraws the level it reaches twice; in a big firefight most of the GPU's time. Never under 8 in a network game, so on the consoles (whose default is 8) it cuts only outside one. |
| `display.specular_light_limit` | `2`; 0 to 128 (0: no limit) | `1` | Drawing. The shine pass of near lights, the costliest pass in a firefight. Never under 2 in a network game. |
| `display.particle_limit` | `1024`; 0 to 1024 (0: no limit) | `512` | CPU and drawing: each particle alive is moved, tested against the level and drawn. Never under 1024 in a network game, so on the original Xbox (whose most is 1024) it cuts only outside one. |
| `tuning.present_mode` | `vblank`; `vblank` or `adaptive` | nothing | Waiting, not work: "adaptive" shows a late frame at once, with a tear, instead of a refresh later. |
| `tuning.particle_thinning` | `1`; 1 to 4 | `2` | Drawing: fewer sprites of loose particles; each is still moved and counted as before. In a network game only past the Xbox's 1024. |
| `tuning.effects` | `full`; `full` or `reduced` or `minimal` | `minimal` | Drawing: "reduced" skips the shine, reflection and grass passes; "minimal" also decals and weather. Lens flares and contrails are always drawn; a network game keeps the grass and weather too. |
| `tuning.shadow_pixels` | `30`; 30 to 400 | `120` | Drawing: each object's shadow redraws the level under it; an object too small for one is not lit for it either. |
| `tuning.object_cull_pixels` | `0`; 0 to 16 | `8` | Drawing, and CPU a frame: small objects are neither lit nor drawn. Never units or projectiles; in a network game only debris. |
| `tuning.texture_cache` | `auto`; "auto", or 19 to 512 MB (and what memory has room for) | nothing | Memory: a bigger cache loads fewer textures from the disc, and leaves less free. |

<!-- end of tuning table -->

## Chat and keyboard

Chat works in a game whose host runs Chupathingy.

- **Controller:** **D-pad up** picks a quick line, **D-pad down** sends it.
  In a team game it goes to your team; in free-for-all, to everyone. The
  lines are `chat.quick_messages` in `config.toml`.
- **USB keyboard** (on a controller port): **T** talks to everyone, **Y** to
  your team, **H** shows the recent lines.

## Map packs and Custom Edition maps

### Xbox map packs (Halo CE+)

Warthog plays community packs of Xbox maps, such as Halo CE+ X (Original
Xbox) by VKMT, beside your retail maps. A pack's maps reuse the retail
maps' file names, so each pack has a folder of its own beside `maps`:
Halo CE+ goes in `D:\maps_cex\`. Copy the contents of the pack's `maps`
folder there, its `maplist.txt` included, and keep the retail maps in
`D:\maps\`. With the packaging script:
`python3 tools/xbox_package.py --maps /path/to/maps --map-pack cex="/path/to/Halo CE+ X/maps" --out ...`.

The pack's maps appear in the multiplayer map list after the retail ones,
marked [CE+] and named as the pack names them (Abyss, Gothra, ...). Online,
a CE+ game is joined only with the same version of the pack, and a console
without it is told which map and folder it needs. The larger CE+ maps use a
campaign map's cache file on the utility partition. Warthog never provides
the pack's files: get them from the pack's release page. The pack's own
menus (`ui.map`) stay unused unless `game.pack_menus = "cex"` is set in
`D:\config.toml`.

### Custom Edition maps

Custom Edition maps go in `D:\maps_ce\`, with no conversion. Their
`bitmaps.map`, `sounds.map` and `loc.map` go beside them. They show in the
multiplayer map list marked [CE], and Online Games lists the Custom Edition
games hosted by PCs and dedicated servers.

The easy way to get them is **Multiplayer > MAP BROWSER**. It lists the
[xboxhomebrew.store](https://xboxhomebrew.store) archive (halomaps.org's
maps) and the store's Xbox map packs, with a picture and details for each.
**A** installs a map, **Y** removes it, and **X** searches. Each download is
checked against the store's hash. When you join a game whose map you don't
have, Online Games offers to download it first.

A console with 128 MB plays them. On a stock 64 MB console they are
experimental: most maps load, and a map too large for the console's memory
is refused with a message. A map without Custom Edition's `bitmaps.map`,
`sounds.map` and `loc.map` beside it is refused with a message too.
[docs/custom-edition.md](docs/custom-edition.md) has the details.

## Building it yourself

Clone with the game:

```sh
git clone --recursive https://github.com/ChupathingyCE/warthog-xbox.git
cd warthog-xbox
```

(In a clone you already have: `git submodule update --init`.)

You need:
- Python 3, [ninja](https://ninja-build.org/) and LLVM (clang and lld-link).
  On macOS: `brew install llvm lld ninja`. On Linux, see the Linux section
  of [docs/building.md](docs/building.md).
- [OXDK](https://github.com/MrMilenko/OXDK) in `~/OXDK` (or `--oxdk DIR`),
  with its `cxbe` built, and your own 5933 Xbox SDK's libraries and headers
  in OXDK's `xbox/xdk/lib` and `xbox/xdk/include`.
- Your own Aug 2001 Direct3D library, `d3d8ntpr.lib` (the `aug01` i386
  build).

Build:

```sh
python3 chupathingyce/configure.py --console-port port/xbox \
    --xbox-d3d8 /path/to/d3d8ntpr.lib --console-no-debug-asserts --console-players 32
ninja xbox                          # build/xbox/default.xbe
port/xbox/tests/run.sh --xbox       # the host tests
```

Or let `python3 tools/easy_build.py` check your tools, ask a few questions,
build and package (`--check` only checks).

Notes:
- `--console-players 32` is the test build. Without it the game's
  configure builds 16, as the Xbox's own game had.
- The Xbox 360 port is
  [ChupathingyCE/warthog-360](https://github.com/ChupathingyCE/warthog-360).
- macOS and Linux build it. Windows: no build path yet. Help is welcome in
  #warthog-dev on the Discord.
- Nothing from Microsoft's SDKs is in this repository, and none of it may be
  committed.

[docs/building.md](docs/building.md) has every step, the options, the
versions tested and how to update the game submodule. Changes to the game
itself go to [ChupathingyCE/chupathingyce](https://github.com/ChupathingyCE/chupathingyce)
([CONTRIBUTING.md](CONTRIBUTING.md)).

## License

Warthog is free software: you can redistribute it and modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License or (at your option) any later
version (`GPL-3.0-or-later`), with the console SDK permission below. It comes
with no warranty. The full text is in [LICENSE](LICENSE).

- **From the GPL change onward.** Warthog follows Chupathingy, which is GPL
  from release 0.8.0. The source at every commit before the change was
  released under [CC0 1.0](LICENSES/CC0-1.0.txt) and stays that way.
- **What Warthog builds on.** The Halo CE decompilation
  ([punpckhdq/halo](https://github.com/punpckhdq/halo) and
  [bnunu/halo-1](https://github.com/bnunu/halo-1)) and OpenCE were released
  under CC0 1.0 when Chupathingy took them, which lets anyone build on them
  under any terms. Their later work is under their own licenses.
- **The game** (the `chupathingyce` submodule) is under its own
  repository's license, with its third-party code, fonts and art under
  theirs.
- **Halo itself is not covered.** The license covers the work of Warthog's
  and Chupathingy's authors. It gives no rights in Halo, its maps or
  anything else Microsoft owns, and no SDK is included.

### Console SDK permission

You may build Warthog yourself with a console maker's SDK (see "Building it
yourself"), and share what you build:

> **Additional permission under GNU GPL version 3 section 7**
>
> If you modify this Program, or any covered work, by linking or combining
> it with the libraries of a Microsoft Xbox or Xbox 360 software development
> kit (such as the Xbox Development Kit and the Xbox 360 SDK, including
> their `xnet.lib` and Direct3D libraries), or a modified version of those
> libraries, containing parts covered by the terms of those kits' licenses,
> the licensors of this Program grant you additional permission to convey
> the resulting work. Corresponding Source for a non-source form of such a
> combination shall include the source code of the covered work, and need
> not include the source code of those libraries.

The permission only lifts the GPL's own objection. It grants no rights in
Microsoft's libraries, whose own terms still apply, and you may remove it
from your copies (section 7). Warthog's own published builds are made only
with free, legally available tools and libraries; none contains code from
Microsoft's SDKs.

## Support

Chupathingy is free and always will be. Support through
[Ko-fi](https://ko-fi.com/milenko) or [Patreon](https://www.patreon.com/c/chupathingy)
goes to running the site and the servers. If there's a specific developer or
port you'd like to support, ask them: they may not be part of our community.

## Credits

- The decompilation: [punpckhdq/halo](https://github.com/punpckhdq/halo) and
  [bnunu/halo-1](https://github.com/bnunu/halo-1), of the Xbox build 2342.
- The game: [Chupathingy](https://github.com/ChupathingyCE/chupathingyce),
  and OpenCE and its contributors, up to October 9, 2026.
- Warthog: [Milenko](https://github.com/MrMilenko) and contributors. The
  toolchain: [OXDK](https://github.com/MrMilenko/OXDK).
- Libraries: KCP and Monocypher (internet play), zlib, and the libraries
  the game uses, with their licenses in the game's `port/third_party`.
  [jsmn](https://github.com/zserge/jsmn) by Serge Zaitsev (MIT), the Map
  Browser's JSON parser (`port/xbox/browser/jsmn.h`).

### Contributors

- [JizzyRivers](https://github.com/JizzyRivers): Custom Edition maps on the
  console, the Map Browser, maps offered on join, and the Linux build fixes.
- [thelinkin3000](https://github.com/thelinkin3000): the Nintendo Switch
  port, now in [ChupathingyCE/warthog-switch](https://github.com/ChupathingyCE/warthog-switch).
- CrunchBite (XLink Kai's developer): XLink Kai's addressing for consoles
  ([docs/xlink.md](docs/xlink.md)), and the idea of checking the console's
  memory and saying so on screen instead of crashing.
- vsod99: the xemu development loop and the memory probe behind the
  cross-play plan.

### Thanks

- Llama Juice (AnthonyChester3D): the texture cache borrowing the tag space
  an Xbox map leaves free, based on Halo 1 Unlimited (CC0).

## Links

- The game: [ChupathingyCE/chupathingyce](https://github.com/ChupathingyCE/chupathingyce)
- Help for playing online and settings: [Chupathingy's help](https://github.com/ChupathingyCE/chupathingyce/blob/main/docs/play/README.md)
- Games online now: [stats.chupathingy.org](https://stats.chupathingy.org)
- Discord: [discord.gg/chupathingy](https://discord.gg/chupathingy)
  (#warthog-support for help, #warthog-dev for development)

Warthog is an unofficial fan project. It isn't affiliated with or endorsed
by Microsoft, Xbox Game Studios, Bungie or Halo Studios. Halo is a trademark
of Microsoft. No game files are included: you bring your own copy. The code is released under the GNU GPL, version 3 or later
(see [License](#license)).
