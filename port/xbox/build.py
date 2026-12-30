"""Ninja rules for an original Xbox build (``ninja xbox``): the port's
build.py, which the game's configure.py loads (--console-port port/xbox;
the game's tools/console_build.py).

The game compiled for the console it was written for, with clang and
lld-link as OXDK (https://github.com/MrMilenko/OXDK) uses them, into
build/xbox/default.xbe. The game compiles against the January 2002 SDK's
declarations (port/include/xdk), as the other ports do, and links with a
later SDK's libraries, except in two places where those changed:

  - Direct3D: later SDKs renumbered the render and texture stage states
    the game sets, so the game needs a Direct3D of its own time. The
    reconstructed libs/d3d8 is written against the January SDK's headers,
    which are not available, so the build links a prebuilt Aug 2001
    Direct3D library, whose numbering is the January SDK's
    (--xbox-d3d8, below).
  - DirectSound: port/xbox/src/xbox_dsound.c translates the January SDK's
    mix bin masks.

From this repository's root, with the game in chupathingyce/ (a submodule):

    python3 chupathingyce/configure.py --console-port port/xbox --xbox-d3d8 LIBRARY
    ninja xbox

The build is generated when OXDK and the Direct3D library are found
(the port's options):

    --oxdk DIR          OXDK's checkout (default OXDK_DIR, or ~/OXDK): its
                        XDK libraries (xbox/xdk/lib) and headers, and cxbe
    --xbox-d3d8 LIBRARY an Aug 2001 Direct3D library (d3d8ntpr.lib, the
                        kernel's boot animation build of that time)

clang and lld-link come from LLVM_DIR, or Homebrew's llvm.

None of the SDK's files belong in this repository. See port/xbox/README.md.
"""

import os
import shlex
import subprocess
from pathlib import Path
from typing import Any, List, Optional

from tools.console_build import ConsolePort, console_defines, console_https_flags, console_https_sources, relative
from tools.ninja_syntax import Writer
from tools.version import version
from tools.windows_build import COMMENT, EXPORTED_INLINE

# this repository's tools (the build's stamp and generated sources), beside
# the port
TOOLS_DIR = relative(Path(__file__).resolve().parents[2] / "tools")

# On GitHub Actions no diagnostic shows its source line: the SDK's headers
# warn (math.h's cabs) and their text is not for a public log
CI_DIAGNOSTIC_FLAGS = ["-fno-caret-diagnostics"] if os.environ.get("GITHUB_ACTIONS") else []

GAME_FLAGS = [
    *CI_DIAGNOSTIC_FLAGS,
    "-target", "i386-pc-windows-msvc",
    "-march=pentium3",
    "-fms-extensions",
    "-fms-compatibility",
    "-fms-compatibility-version=13.10",
    "-O2",
    # the game keeps EBP frames (MSVC /Oy-): its stack walker follows them,
    # for the crash reports in debug.txt. A function that calls no other
    # (the vector math, the small getters) is built without one: three
    # instructions fewer on each call and a seventh register for its code.
    # A crash inside one still names it (the processor's address) and the
    # chain from its caller's caller on; only that caller is not named
    "-fno-omit-frame-pointer",
    "-momit-leaf-frame-pointer",
    "-fcommon",
    # each function in a section of its own, so that the linker leaves out
    # the ones nothing calls (/opt:ref, LINK_FLAGS): the debug decomp has
    # about 1,400 of them (editor and tool code, unused math), 240 KB of the
    # image a 64 MB console has back. The data stays as it was, in one
    # section a unit: the decomp's globals keep their neighbors
    "-ffunction-sections",
    "-D_XBOX", "-D_X86_", "-D_NTOS_", "-D_MT",
    # the console's own capacity (port/linux/include/halo_port_capacity.h)
    "-DHALO_XBOX_CONSOLE",
    # Delta Peer as a client (port/linux/src/delta_peer_game.c)
    "-DHALO_CONSOLE_DELTA",
    # the memory class, 64 MB or more (port/linux/include/halo_console_memory.h,
    # port/xbox/src/xbox_memory.c)
    "-DHALO_CONSOLE_MEMORY_CLASS",
    # the reports of joined games (port/console/reports, port/xbox/src/
    # xbox_reports.c)
    "-DHALO_CONSOLE_GAME_REPORTS",
    # the claim of the console's own line in each online game, hosted or
    # joined (port/console/reports/console_claims.c, port/xbox/src/
    # xbox_claims.c)
    "-DHALO_CONSOLE_GAME_CLAIMS",
    # no warnings, as the decomp's code has many, but one: a variable read
    # before it is set, as "T *x = &x[i];", where MSVC's 2001 compiler read
    # the global x and clang reads the new local (a10's fog screen crash).
    # Not the "sometimes" form: in the decomp those are the defaults of
    # switches that assert, which the testers' build leaves out
    "-Wno-everything",
    "-Werror=uninitialized",
    "-Wno-sometimes-uninitialized",
    "-Wno-uninitialized-const-pointer",
    "-Wno-error=incompatible-pointer-types",
    "-Wno-error=incompatible-function-pointer-types",
    "-Wno-error=int-conversion",
    "-Wno-error=implicit-function-declaration",
    "-Wno-error=implicit-int",
    "-Wno-error=return-type",
]

# the platform units, compiled with the SDK's own headers (OXDK's flags)
SUPPORT_FLAGS = [
    *CI_DIAGNOSTIC_FLAGS,
    "-target", "i386-pc-windows-msvc",
    "-march=pentium3",
    "-fms-extensions",
    "-fms-compatibility",
    "-fms-compatibility-version=13.10",
    "-O2",
    "-D_XBOX", "-D_X86_", "-DWIN32_LEAN_AND_MEAN", "-D_NTOS_", "-D_MT",
    # (the joined invite internet play keeps, and network.report_joined_games:
    # the reports of joined games, GAME_FLAGS)
    "-DHALO_CONSOLE_GAME_REPORTS",
    "-Wno-microsoft-include", "-Wno-pragma-pack", "-Wno-ignored-pragmas",
    "-Wno-deprecated-declarations", "-Wno-writable-strings", "-Wno-microsoft-cast",
    "-Wno-unknown-pragmas", "-Wno-extra-tokens", "-Wno-nonportable-include-path",
    "-Wno-typedef-redefinition", "-Wno-missing-prototype-for-cc", "-Wno-comment",
    # clang's va_start in place of the SDK's address arithmetic, which breaks
    # once a variadic function is inlined (port/xbox/include/xbox_stdarg.h)
    "-include", "$xbox_port/include/xbox_stdarg.h",
    # a format and its arguments that disagree are errors (the console's C
    # runtime has no %z, %ll, %j or %hh either)
    "-Wformat", "-Werror=format",
    # (a variable read before it is set: GAME_FLAGS)
    "-Werror=uninitialized", "-Wno-sometimes-uninitialized", "-Wno-uninitialized-const-pointer",
    # (the functions nothing calls left out, as the game's: GAME_FLAGS)
    "-ffunction-sections",
]
# the platform code that runs at the start, at a join or once a second at
# most, built for size: the settings' TOML parser and table, the tunnel's key
# exchange and signatures (Monocypher, p2p_crypto.c), the game list, the
# claim and the player key. Monocypher alone goes from 83 KB to 18 KB
COLD_FLAGS = ["-Os"]
# With --xbox-os-game-dirs (off by default), the game's directories below
# are built -Os like the port's cold units, for a smaller image. They are not
# all cold: the texture and sound caches (cache/), the HUD, first-person
# weapons and draw_string (interface/), the scripts' runtime (hs/), wind and
# the shaders, devices, tag_groups and bitmaps all run every frame or tick.
# What it costs in frame time is not measured yet, so the default build
# stays -O2. Measured on the 32-player build: .text 2,424 -> 2,368 KB, 56 KB
# of the image a 64 MB console would have back (every game unit -Os would be
# 324 KB).
COLD_GAME_DIRS = (
    "source/bink/", "source/bitmaps/", "source/cache/", "source/cutscene/", "source/devices/",
    "source/dialogs/", "source/editor/", "source/hs/", "source/interface/", "source/saved films/",
    "source/saved games/", "source/scenario/", "source/shaders/", "source/shell/", "source/strings/",
    "source/tag_files/", "source/text/", "source/tool/",
)
# the port's own units (not the decomp's, whose globals keep their
# neighbors: GAME_FLAGS) with each global in a section of its own, so that
# the linker leaves out the data nothing reads too: tables of the desktop's
# map families and HaloMD's names, the zlib's and the tunnel's unused
# constants, about 16 KB
PORT_DATA_FLAGS = ["-fdata-sections"]
# the zlib the game's tree carries (the cache files' decompression) is a
# library, not the decomp's code, so its globals need no neighbors either:
# built with PORT_DATA_FLAGS, its compressor (deflate.c, trees.c), which the
# console never calls, is left out with the tables that held it in (20 KB)
GAME_LIBRARY_DIRS = ("source/memory/zlib/",)
COLD_SOURCES = (
    "console_link.c", "qrcodegen.c", "xbox_console_link.c",
    "xbox_claim.c", "xbox_claim_run.c", "xbox_config.c", "xbox_coop_name.c", "xbox_cpu.c", "xbox_direct_join.c",
    "xbox_game_list_fetch.c", "xbox_game_list_parse.c", "xbox_game_list_text.c", "xbox_log_tag.c",
    "xbox_https.c", "xbox_memory.c", "xbox_player_key.c", "xbox_reports.c", "xbox_stack.c", "xbox_xlink.c",
    "console_reports.c", "game_report.c", "console_claims.c", "xbox_claims.c",
    "monocypher.c", "monocypher-ed25519.c", "p2p_crypto.c", "port_config.c", "tomlc17.c",
)
# the port's game code that runs at a map's load or in the menus, built for
# size like COLD_SOURCES: Custom Edition maps' loader (not content_vorbis.c,
# which decodes as a sound plays), the map families and packs, the PAL tags,
# the menus' map list and the statistics recorder. About 35 KB
COLD_PORT_GAME_SOURCES = (
    "ce_bsp.c", "ce_functions.c", "ce_hud.c", "ce_map_checks.c", "ce_models.c", "ce_repairs.c", "ce_resources.c",
    "game_stats.c", "map_families.c", "map_packs.c", "opensauce_map.c", "pal_tags.c", "spv3_mode.c", "ui_map_list.c",
    # (network co-op's, which only a co-op game runs: built for size too)
    "network_coop.c", "network_actors.c", "coop_spectate.c", "coop_scripts.c", "coop_progress.c",
)
SUPPORT_CXX_FLAGS = ["-fno-exceptions", "-fno-rtti", "-fno-threadsafe-statics"]

LINK_FLAGS = [
    # (the main thread's stack: 512 KB, the retail game's, all of it
    # committed on the console. The deepest seen in any debug.txt is 279 KB,
    # a campaign mission, with the debug asserts in; it was 1 MB, then 768 KB. /fixed: no .reloc section, as the retail game.
    # The Xbox loads an image only at its base, and cxbe's fixups are a no-op
    # when the PE's base is the XBE's 0x10000; the section took 119 KB)
    "/nologo", "/subsystem:windows", "/fixed", "/base:0x00010000", "/stack:524288",
    "/machine:x86", "/entry:mainCRTStartup",
    # the functions nothing calls are left out (-ffunction-sections), and two
    # that compile the same are folded into one only if nothing takes either's
    # address (safeicf: clang's .llvm_addrsig marks those), since the game
    # compares function pointers (hs.c tells a script macro by its parser's).
    # About 12 KB of code and constants
    "/opt:ref,safeicf", "/nodefaultlib", "/safeseh:no",
    "/merge:.edata=.edataxb", "/errorlimit:0", "--rsp-quoting=posix",
]
# (the SDK's D3DX is built on its own Direct3D; port/xbox/src/xbox_d3dx.c has
# the four functions the game calls)
LIBRARIES = [
    "libcmt.lib", "oldnames.lib", "xboxkrnl.lib", "dsound.lib", "xnet.lib", "xapilib.lib", "xkbd.lib",
]
# the game's directories the build takes from (under the game's root). The
# game's own units are named below by file name and found through its module
# manifest (tools/modules.txt: ConsolePort.manifest().find), wherever they
# are; a path is the third-party code's, which the manifest does not list
XDK_INCLUDE = Path("port/include/xdk")
LINUX_SRC = Path("port/linux/src")
PORT_LINUX_INCLUDE = Path("port/linux/include")
PORT_LINUX_GAME = Path("port/linux/game")
# internet play's sources (port/xbox/p2p/platform.h)
KCP_DIR = Path("port/third_party/kcp")
MONOCYPHER_DIR = Path("port/third_party/monocypher")
P2P_SOURCES = [
    "p2p.c", "p2p_probe.c", "p2p_signal.c", "p2p_crypto.c", KCP_DIR / "ikcp.c",
    MONOCYPHER_DIR / "monocypher.c", MONOCYPHER_DIR / "monocypher-ed25519.c",
]
# Delta Peer's (docs/delta.md), as the desktop builds compile them: the wire
# format, a session as a client, and the game's session over the game's
# sockets, which wires play together (delta_compat.c), and the signed legacy
# table (delta.c, without its thread: the game list's thread fetches it)
# the map lists' names fitted to their boxes (ui_widget.c under HALO_MAP_LIST,
# chupathingyce's menu_text_fit.c since the lists were widened)
MENU_TEXT_SOURCES = ["menu_text_fit.c"]

DELTA_SOURCES = ["delta_wire.c", "delta_peer.c", "delta_chat.c", "delta_chat_words.c",
                 "delta_chat_bridge.c",
                 "delta_peer_game.c", "delta_compat.c",
                 # the signed legacy table, fetched over HTTPS
                 # (HALO_CONSOLE_HTTPS: port/xbox/src/xbox_https.c asks)
                 "delta.c"]
# Link Profile with the console's own key (the game's port/console/link:
# console_link.c over port/xbox/src/xbox_console_link.c's hooks, the panel
# over Online Games, game/xbox_browser_screen.c), and the QR code it shows
CONSOLE_LINK_DIR = Path("port/console/link")
# the reports of joined games (the game's port/console/reports, and its
# report's JSON, port/linux/src/game_report.c), over port/xbox/src/
# xbox_reports.c's hooks; and the claims of the console's own lines, over
# port/xbox/src/xbox_claims.c's
CONSOLE_REPORTS_SOURCES = ["console_reports.c", "game_report.c", "console_claims.c"]
QRCODEGEN_DIR = Path("port/third_party/qrcodegen")
# the settings, D:\config.toml: the desktop builds' port_config.c and its
# TOML parser (tools/linux_build.py's TOML_DIR)
CONFIG_SOURCE = "port_config.c"
TOMLC17_DIR = Path("port/third_party/tomlc17")
# the port's zlib (tools/linux_build.py's ZLIB_*): what the game's map
# decompression inflates with (cache_files_decompress_windows.c), its names
# prefixed z_
ZLIB_DIR = Path("port/third_party/zlib")
ZLIB_SOURCES = ("adler32.c", "crc32.c", "inffast.c", "inflate.c", "inftrees.c", "uncompr.c", "zutil.c")
ZLIB_DEFINES = ("-DZ_PREFIX", "-Dz_errmsg=z_port_errmsg")
# (the game's C++ sources, game_sources having its C only: the manifest's
# game-cxx set, source/main/d3d_intimacy.cpp)
# port/linux/game's sources the console builds too
XBOX_PORT_GAME_SOURCES = [
    "audio_probe.c", "chat.c", "follow_camera.c", "map_families.c", "network_damage.c", "network_distributed.c", "network_game_layout.c",
    "network_objects.c", "network_rules.c", "pal_tags.c", "powerup_timers.c", "render_interpolation.c",
    # the menus' map list and the Xbox map packs (maps_cex: Halo CE+), as
    # the desktop builds have them (HALO_MAP_LIST, below)
    "map_packs.c", "ui_map_list.c",
    # the statistics recorder, for the reports of joined games
    # (HALO_CONSOLE_GAME_REPORTS)
    "game_stats.c",
    # Custom Edition maps (HALO_CUSTOM_EDITION, below): their tag cache is the
    # Xbox's memory at their own addresses (src/xbox_memory.c, src/xbox_ce_files.c)
    "ce_bsp.c", "ce_functions.c", "ce_hud.c", "ce_map_checks.c", "ce_models.c", "ce_repairs.c", "ce_resources.c",
    "content_vorbis.c",
    # (the game's one SHA-256: p2p_crypto.c's, and the one ce_map_checks.c,
    # ce_models.c and ce_resources.c name: the Xbox hashes no map,
    # CE_MAP_HASHED is 0 there)
    "content_sha256.c",
    # Stubbs the Zombie's mode (stubbs_mode_active, which the scripts' compiler
    # asks): the game's since chupathingyce 95871e3a
    "stubbs_mode.c",
    # SPV3 mode and OpenSauce's maps (spv3_mode_*, opensauce_map_*, which the
    # Custom Edition loader, the scripts and the HUD ask): the game's since
    # chupathingyce #1385 and #1490. Both stay off here: SPV3 mode only runs
    # on the 64-bit desktop builds that map OpenSauce's larger tag window,
    # and OpenSauce's module only where the tag validator checks its layout,
    # so the console reads a map as it did before
    "spv3_mode.c", "opensauce_map.c",
    # what kind of map is loaded, decided once as it opens (map_kind_*,
    # which the loader and the features ask): the game's since #2259
    "map_kind.c",
    # Chimera's list of Custom Edition maps made for Halo PC's look
    # (ce_gearbox_maps_*, which the loader and the HUD ask)
    "ce_gearbox_maps.c",
    # the host's checks of its players (line of sight, evidence, conduct
    # rules), which the network code asks: the game's since #689 and #694
    "conduct_rules.c", "host_evidence.c", "line_of_sight.c",
    # network co-op, hosted from the Multiplayer menu's ONLINE CO-OP and
    # joined from the lists, 4 players at most (COOP_DEFINES, below): the
    # co-op layer, its AI sync, its spectating, its scripts' answers and the
    # levels won recorded in every machine's profiles, as the desktop builds
    # play it. Not the extra enemies (coop_enemies.c): an Xbox host plays
    # the level's own
    "network_coop.c", "network_actors.c", "coop_spectate.c", "coop_scripts.c", "coop_progress.c",
    # the host's own rules (network.item_respawn, network.host_spectates:
    # game_engine.c, director.c and follow_camera.c ask), the game's since
    # #2887: both off by default, so a game plays as before
    "host_rules.c",
    # this copy's title (title_current, which the game lists and the host's
    # answer to a search ask, so another title's games stay out of Halo's
    # lists): the game's since #2999. The Xbox is Halo 1 (the game's
    # #3866 retired Project Ark's mode, ark_mode.c, that it asked before)
    "titles.c",
    # (and the mode titles.c asks in a newer game: never on here either)
    "halo2_mode.c",
    # whether a determinism check runs (player_control.c and the server ask
    # since the game's #3017): its empty answers here, the console having no
    # network test (HALO_CONSOLE_NO_NETWORK_TEST)
    "determinism_check.c",
]
# network co-op on the console (halo_console_features.h): ONLINE CO-OP in the
# Xbox's menus, and co-op games of 4 players at most, for a 64 MB console's
# memory
# memory, its large tables taken from the heap only while a co-op game needs
# them (about 220 KB)
# memory; the host's lobby line saying who can join, and 8 players at most in
# a game hosted for the internet (game/xbox_host_status.c)
COOP_DEFINES = ["-DHALO_CONSOLE_NETWORK_COOP", "-DHALO_CONSOLE_COOP_PLAYERS=4", "-DHALO_CONSOLE_COOP_HEAP",
                "-DHALO_CONSOLE_NO_COOP_ENEMIES", "-DHALO_CONSOLE_HOST_STATUS",
                "-DHALO_CONSOLE_ONLINE_HOST_PLAYERS=8"]
# the multiplayer bots, on a host (--xbox-bots): the game's mpbots, as the
# desktop builds play them, and the map navigation they search over, in XBE
# sections of their own loaded only while a host has bots
# (include/bots/xbox_bots_section.h, game/xbox_bots.c)
BOTS_DEFINES = ["-DHALO_MPBOTS=1", "-DHALO_AI_NAV=1", "-DHALO_CONSOLE_MPBOTS"]
BOTS_SOURCES = ["mpbots.c", "mpbots_lobby.c", "mpbots_roles.c", "mpbots_routes.c", "mpbots_squads.c",
                "mpbots_vantage.c", "ai_nav.c"]
# (their constants and data in the code's section: one section with the
# file's bytes, XBOTS, and one of zeros, XBOTSB)
BOTS_LINK_FLAGS = ["/merge:XBOTSR=XBOTS", "/merge:XBOTSD=XBOTS"]
# the menus' map list filled by the port, with the map packs' maps
# (port/common/ui/game/ui_map_list.c, map_packs.c), on the console too
MAP_LIST_DEFINES = ["-DHALO_MAP_LIST", "-DHALO_CUSTOM_EDITION", "-DHALO_CONSOLE_MAP_BROWSER",
                    # (the console capabilities Custom Edition maps use: halo_port_features.h)
                    "-DHALO_CONSOLE_CE_BITMAPS", "-DHALO_CONSOLE_CE_SHARED_TAG_CACHE",
                    "-DHALO_CONSOLE_CE_MODEL_DATA_WINDOWS"]
# d3d_intimacy.cpp reads the device as the January library named it; the
# kernel's build of the Aug 2001 library has it in its own namespace (the
# same layout)
ALTERNATE_NAMES = [
    "/alternatename:?g_Device@D3D@@3VCDevice@1@A=?g_Device@D3DK@@3VCDevice@1@A",
]


def _quote(path: Any) -> str:
    text = str(path).replace(os.sep, "/")
    return shlex.quote(text)


def add_arguments(parser: Any) -> None:
    """the port's own configure.py options"""
    parser.add_argument(
        "--xbox-d3d8",
        metavar="LIBRARY",
        type=Path,
        help="an Aug 2001 Direct3D library (d3d8ntpr.lib) for the original Xbox build, `ninja xbox` (port/xbox/README.md)",
    )
    parser.add_argument(
        "--oxdk",
        metavar="DIR",
        type=Path,
        help="OXDK checkout for `ninja xbox` (default: OXDK_DIR, or ~/OXDK)",
    )
    parser.add_argument(
        "--xbox-os-game-dirs",
        action="store_true",
        help="build the game's menu, script, cache, tag and text code -Os for a 56 KB smaller XBE; "
             "frame time not yet measured (port/xbox/build.py, COLD_GAME_DIRS)",
    )
    parser.add_argument(
        "--xbox-bots",
        action="store_true",
        help="the multiplayer bots on a host (the game's mpbots and its map navigation, ai_nav: "
             "port/xbox/README.md, Bots), in a section of the XBE loaded only while a game hosted here has bots",
    )
    parser.add_argument(
        "--xbox-old-flag-files",
        action="store_true",
        help="also read the switch files config.toml replaced (D:\\memory_64.txt, join.txt and the rest), "
             "as builds before 0.9.1 did (port/xbox/README.md)",
    )


# The XBE's certificate (include/xbox_saves.h has the same numbers): Warthog's
# own title ID ("CH" and 1; never the retail game's 0x4D530004), the ID of
# the builds before 0.9.1 (cxbe's default, 0xFFFF0002) as an alternate so
# their saves can be copied over (src/xbox_saves.c), and the retail game's
# rating, M (2), so the dashboard's parental control works as it did.
XBE_TITLE_ID = "43480001"
XBE_OLD_TITLE_ID = "FFFF0002"
XBE_RATINGS = "2"
# (the dashboard's pictures of the game: port/xbox/art, tools/xbox_images.py)


def _cxbe_certificate_flags(cxbe: Path, port_dir: Path) -> List[str]:
    """cxbe's options for the certificate and the pictures, those this cxbe
    has: an OXDK from before -TITLEID builds the XBE as before (cxbe's
    default title ID), with a note to update it."""
    try:
        usage = subprocess.run([str(cxbe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
                               check=False).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        usage = ""
    art = port_dir / "art"
    flags: List[str] = []
    if "-TITLEID" in usage:
        flags += [f"-TITLEID:{XBE_TITLE_ID}", f"-ALTTITLEID:{XBE_OLD_TITLE_ID}", f"-RATINGS:{XBE_RATINGS}"]
    if "-TITLEIMAGE" in usage:
        flags.append(f"-TITLEIMAGE:{_quote(art / 'TitleImage.xbx')}")
    if "-SAVEIMAGE" in usage:
        flags.append(f"-SAVEIMAGE:{_quote(art / 'SaveImage.xbx')}")
    if "-TITLEID" not in usage or "-SAVEIMAGE" not in usage:
        print("port/xbox: this OXDK's cxbe has no -TITLEID/-SAVEIMAGE: the XBE keeps cxbe's title ID "
              "0xFFFF0002, no rating and no save picture (update OXDK and run make in xbox/tools/cxbe)")
    return flags


def _oxdk_dir(sln: Any) -> Path:
    value = getattr(sln.args, "oxdk", None) or os.environ.get("OXDK_DIR") or Path.home() / "OXDK"
    return Path(value).expanduser().resolve()


def _d3d8_library(sln: Any) -> Optional[Path]:
    value = getattr(sln.args, "xbox_d3d8", None)
    return Path(value).expanduser().resolve() if value else None


def _llvm_tool(name: str) -> str:
    llvm = os.environ.get("LLVM_DIR")
    for directory in ([Path(llvm) / "bin"] if llvm else []) + [Path("/opt/homebrew/opt/llvm/bin"),
                                                             Path("/usr/local/opt/llvm/bin")]:
        if (directory / name).is_file():
            return str(directory / name)
    return name


def _inline_export_wrapper(port: ConsolePort, source: Path, build_dir: Path) -> Path:
    """As the Windows build's (tools/windows_build.py): a unit that defines
    an __inline function other units call through a prototype is compiled
    through a wrapper that takes the functions' addresses, so that clang
    emits them (as COMDATs) even where it inlined every call."""
    if source.suffix != ".c":
        return source
    names = EXPORTED_INLINE.findall(COMMENT.sub("", source.read_text(encoding="utf-8", errors="replace")))
    if not names:
        return source
    wrapper = port.output_path(build_dir / "inline_exports", source)
    text = (
        "/* generated by port/xbox/build.py: see _inline_export_wrapper */\n"
        f'#include "{source.resolve().as_posix()}"\n'
        "static void *const halo_xbox_inline_exports[] __attribute__((used)) = {\n"
        + "".join(f"\t(void *){name},\n" for name in names)
        + "};\n"
    )
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    if not wrapper.is_file() or wrapper.read_text(encoding="utf-8") != text:
        wrapper.write_text(text, encoding="utf-8")
    return wrapper


def configure_inputs(port: ConsolePort) -> List[Path]:
    """Files whose change must re-run configure.py."""
    return [port.path("src"), port.path("game"), port.path("p2p")]


def generate(n: Writer, sln: Any, port: ConsolePort) -> None:
    game = port.game
    PORT_DIR = port.root
    oxdk = _oxdk_dir(sln)
    xdk = oxdk / "xbox" / "xdk"
    cxbe = oxdk / "xbox" / "tools" / "cxbe" / "cxbe"
    d3d8 = _d3d8_library(sln)
    if not (xdk / "lib" / "xboxkrnl.lib").is_file() or not d3d8 or not d3d8.is_file():
        return
    build_dir: Path = sln.build_dir / "xbox"
    obj_dir = build_dir / "obj"
    gen_dir = build_dir / "gen"
    exe = build_dir / "halo.exe"
    xbe = build_dir / "default.xbe"

    n.comment("Original Xbox build (ninja xbox)")
    n.variable("xbox_port", _quote(PORT_DIR))
    n.variable("xbox_cc", _llvm_tool("clang"))
    n.variable("xbox_link", _llvm_tool("lld-link"))
    n.rule(
        name="xbox_cc",
        command="$xbox_cc -MD -MF $out.d $cflags -c $in -o $out",
        description="XBOX CC $out",
        depfile="$out.d",
        deps="gcc",
    )
    # the bots' units, their sections named again for the XBE sections of
    # their own (include/bots/xbox_bots_section.h)
    n.rule(
        name="xbox_cc_bots",
        command=f"$xbox_cc -MD -MF $out.d $cflags -c $in -o $out && $python "
                f"{_quote(TOOLS_DIR / 'xbox_rename_sections.py')} $out .text=XBOTS .rdata=XBOTSR .data=XBOTSD "
                ".bss=XBOTSB",
        description="XBOX CC $out",
        depfile="$out.d",
        deps="gcc",
    )
    n.rule(
        name="xbox_lld",
        # (tools/zero_urw.py: the SDK libraries' uninitialized data, which lld fills)
        command="$xbox_link $ldflags /map:$map /out:$out @$out.rsp && $python tools/zero_urw.py $out $map",
        description="XBOX LINK $out",
        rspfile="$out.rsp",
        rspfile_content="$in_newline $libs",
    )
    n.rule(
        name="xbox_cxbe",
        command=f"{_quote(cxbe)} -MODE:RETAIL -TITLE:\"Warthog\" -LIMIT64MB:no "
                + " ".join(_cxbe_certificate_flags(cxbe, PORT_DIR)) + " -OUT:$out $in$bots",
        description="XBOX XBE $out",
    )
    n.rule(
        name="xbox_source",
        command=f"$python {_quote(TOOLS_DIR / 'xbox_sources.py')} $kind $in $out",
        description="XBOX GEN $out",
        restat=True,
    )
    n.rule(
        name="xbox_msvc_semantics",
        command=f"$python {_quote(game / 'tools' / 'linux_msvc_semantics.py')} --output $out $scan",
        description="XBOX MSVC SEMANTICS $out",
        restat=True,
    )

    # the stamp of this build (xbox_memory.c logs it): written on every
    # ninja run, from the commit and the time (tools/xbox_stamp.py)
    stamp_source = gen_dir / "xbox_build_stamp.c"
    n.rule(
        name="xbox_stamp",
        command=f"$python {_quote(TOOLS_DIR / 'xbox_stamp.py')} $out",
        description="XBOX STAMP $out",
        restat=True,
    )
    n.build(outputs="xbox_stamp_always", rule="phony")
    n.build(outputs=stamp_source, rule="xbox_stamp", implicit=[TOOLS_DIR / "xbox_stamp.py", "xbox_stamp_always"])

    semantics_header = build_dir / "halo_msvc_semantics.h"
    game_headers = port.game_headers()
    # (the file-scope struct tags only: clang's MSVC target already gives a C
    # __inline function MSVC's pick-any COMDAT, which the other ports' weak
    # symbols stand in for)
    n.build(outputs=semantics_header, rule="xbox_msvc_semantics",
            implicit=[game / "tools" / "linux_msvc_semantics.py", *game_headers],
            variables={"scan": f"--tags {_quote(game / 'source')}"})

    objects: List[Path] = []
    # the game's file names as the game spells them ("source/game/game.c",
    # not "chupathingyce/source/game/game.c"): the log's and the asserts'
    # names stay the desktop builds', and the build is the same wherever the
    # game is checked out
    file_names = f"-fno-file-reproducible -fmacro-prefix-map={_quote(game.as_posix() + '/')}=" if game != Path(".") else ""

    def add_object(source: Path, cflags: str, implicit: List[Path] = (), compiled: Optional[Path] = None,
                   rule: str = "xbox_cc") -> None:
        obj = obj_dir / source.relative_to(build_dir) if build_dir in source.parents else port.output_path(obj_dir, source)
        obj = obj.with_suffix(obj.suffix + ".obj")
        objects.append(obj)
        n.build(outputs=obj, rule=rule, inputs=compiled or source,
                implicit=[*implicit, *([source] if compiled and compiled != source else [])],
                variables={"cflags": f"{cflags} {file_names}".rstrip()})

    # configure.py's console options (--release, --console-players,
    # --console-debug-tools, --console-no-debug-asserts: tools/console_build.py)
    defines = console_defines(sln)
    players_flag = next(define for define in defines if define.startswith("-DHALO_CONSOLE_PLAYERS="))
    prefix_header = PORT_DIR / "include" / "halo_xbox_prefix.h"
    # the game's sources, defines and include directories (port/linux/port.json)
    config = port.load_port_config()
    game_cflags = " ".join([
        " ".join(GAME_FLAGS),
        *defines,
        *MAP_LIST_DEFINES,
        *COOP_DEFINES,
        *(BOTS_DEFINES if getattr(sln.args, "xbox_bots", False) else []),
        f"-include {_quote(prefix_header)}", f"-include {_quote(semantics_header)}", f"-iquote {_quote(game)}",
        port.game_defines_and_includes(config, _quote), f"-idirafter {_quote(game / XDK_INCLUDE)}",
        f"-idirafter {_quote(xdk / 'include')}",
        # the port's own headers (halo_menus.h, halo_keyboard.h), after the
        # SDK's so its C runtime headers win
        f"-idirafter {_quote(game / PORT_LINUX_INCLUDE)}",
        # the PC port's game headers the shared sources include (network
        # co-op's among them)
        f"-idirafter {_quote(game / PORT_LINUX_GAME)}",
    ])
    # (the game's -Os directories, only when asked for: COLD_GAME_DIRS)
    os_game_dirs = getattr(sln.args, "xbox_os_game_dirs", False)
    for source, flags in port.game_units(sln, config):
        if port.game_relative(source).startswith(GAME_LIBRARY_DIRS):
            flags = [*flags, *PORT_DATA_FLAGS]
        # (the script console is not the console's: telnet_console.h)
        if port.game_relative(source) == "source/networking/telnet_console.c":
            continue
        cold = COLD_FLAGS if os_game_dirs and port.game_relative(source).startswith(COLD_GAME_DIRS) else []
        add_object(source, " ".join(["-std=gnu89", game_cflags, *flags, *cold]), [semantics_header, prefix_header],
                   _inline_export_wrapper(port, source, build_dir))
    # the game's C++, which the native builds replace (d3d8_gl.c): the frame
    # counter read out of the console's Direct3D device
    modules = port.manifest()

    def unit(name: Any) -> Path:
        """one of the game's units by its file name, wherever the manifest has
        it (a path: third-party code, under the game's root)"""
        return modules.find(name) if isinstance(name, str) else game / name

    for source in modules.units("game-cxx"):
        add_object(source, f"-fno-exceptions {game_cflags}", [semantics_header, prefix_header])
    # one pick-any copy of each header inline that units call through a
    # prototype (see the file)
    add_object(unit("msvc_comdat.c"), f"-std=gnu89 {game_cflags}",
               [semantics_header, prefix_header])
    # the native builds' game code the console plays the same (their netcode,
    # so it plays with them; PAL tags; frame interpolation), but not their
    # screens of the game list, which draw through their platform layer
    for name in [*XBOX_PORT_GAME_SOURCES, *(BOTS_SOURCES if getattr(sln.args, "xbox_bots", False) else [])]:
        # (a Custom Edition map's converted vertices: port/xbox/src/xbox_ce_files.c)
        vertex_flags = ["-DXPhysicalAlloc=xbox_ce_vertex_alloc", "-DXPhysicalFree=xbox_ce_vertex_free"] \
            if name in ("ce_bsp.c", "ce_models.c") else []
        # (and on a 64 MB console, what a map's load takes a while out of the
        # texture cache's memory, lent: the same file)
        # (the game's heap, cseries.h's malloc, in two; the C runtime's in the
        # decoder)
        if name in ("ce_map_checks.c", "ce_resources.c"):
            vertex_flags = ["-Ddebug_malloc=xbox_ce_debug_malloc", "-Ddebug_realloc=xbox_ce_debug_realloc",
                            "-Ddebug_free=xbox_ce_debug_free"]
        if name == "content_vorbis.c":
            vertex_flags = ["-Dmalloc=platform_ce_scratch_malloc", "-Drealloc=platform_ce_scratch_realloc",
                            "-Dfree=platform_ce_scratch_free"]
        cold = COLD_FLAGS if name in COLD_PORT_GAME_SOURCES else []
        # (the bots' threads, include/bots/pthread.h; each variable in a section
        # of its own, so that what nothing uses is left out of theirs)
        if name in BOTS_SOURCES:
            vertex_flags = ["-fno-common", f"-I{_quote(PORT_DIR / 'include' / 'bots')}", "-include",
                            _quote(PORT_DIR / "include" / "bots" / "xbox_bots_section.h")]
        add_object(unit(name), " ".join(["-std=gnu89", game_cflags, *PORT_DATA_FLAGS, *vertex_flags, *cold]),
                   [semantics_header, prefix_header], rule="xbox_cc_bots" if name in BOTS_SOURCES else "xbox_cc")

    # the map lists' names fitted to their boxes (menu_text_fit.c: C and the
    # runtime alone), which ui_widget.c calls under HALO_MAP_LIST
    for source in MENU_TEXT_SOURCES:
        add_object(unit(source), " ".join(["-std=gnu89", game_cflags, *PORT_DATA_FLAGS]),
                   [semantics_header, prefix_header])

    # the console's own game code: its Online Games screen, and the Delta
    # profile panel over it
    link_include = f"-I{_quote(game / CONSOLE_LINK_DIR)}"
    for source in sorted((PORT_DIR / "game").glob("*.c")):
        # (the version watermark names the build: "0.9.2-dev (1a2b3c4)")
        version_flags = [f'-DHALO_VERSION=\\"{version()}\\"'] if source.name == "xbox_desktop_stubs.c" else []
        add_object(source, " ".join(["-std=gnu89", game_cflags, link_include, *PORT_DATA_FLAGS, *version_flags]),
                   [semantics_header, prefix_header])
    add_object(unit("console_link_panel.c"),
               " ".join(["-std=gnu89", game_cflags, link_include, *PORT_DATA_FLAGS]), [semantics_header, prefix_header])

    # (the old switch files beside default.xbe, read only when asked for:
    # src/xbox_config.c)
    old_flag_files = ["-DXBOX_OLD_FLAG_FILES"] if getattr(sln.args, "xbox_old_flag_files", False) else []
    support_cflags = " ".join([*SUPPORT_FLAGS, players_flag, *old_flag_files, f"-iquote {_quote(game)}",
                               link_include, f"-I{_quote(xdk / 'include')}"])
    for source in sorted((PORT_DIR / "src").glob("*.c")):
        # (the audio probe's recording of the console's own output is a
        # developer's tool: only in a build with --console-debug-tools, as the
        # probe itself, include/halo_xbox_features.h)
        if source.name == "xbox_audio_capture.c" and "-DHALO_CONSOLE_DEBUG_TOOLS" not in defines:
            continue
        # (the reports name the build: "Warthog 0.8.1d"; the listing too)
        version_flags = [f'-DHALO_VERSION=\\"{version()}\\"'] if source.name in ("xbox_reports.c", "xbox_host_list.c") else []
        add_object(source, " ".join([support_cflags, *PORT_DATA_FLAGS, *version_flags,
                                     *(COLD_FLAGS if source.name in COLD_SOURCES else [])]))
    add_object(stamp_source, support_cflags)
    for source in sorted((PORT_DIR / "src").glob("*.cpp")):
        add_object(source, " ".join([support_cflags, *PORT_DATA_FLAGS, *SUPPORT_CXX_FLAGS]))
    link_cflags = " ".join([*SUPPORT_FLAGS, *COLD_FLAGS, *PORT_DATA_FLAGS, "-std=gnu11", link_include,
                            f"-I{_quote(game / QRCODEGEN_DIR)}", f"-I{_quote(xdk / 'include')}"])
    for source in ("console_link.c", QRCODEGEN_DIR / "qrcodegen.c"):
        add_object(unit(source), link_cflags)
    reports_cflags = " ".join([*SUPPORT_FLAGS, *COLD_FLAGS, *PORT_DATA_FLAGS, "-std=gnu11", f"-iquote {_quote(game)}",
                               "-include", _quote(PORT_DIR / "include" / "xbox_c99.h"), f"-I{_quote(xdk / 'include')}"])
    for source in CONSOLE_REPORTS_SOURCES:
        add_object(unit(source), reports_cflags, [PORT_DIR / "include" / "xbox_c99.h"])
    for kind, source in (("common", unit("halo_linker_common.c")), ("bink", unit("bink_null.c"))):
        generated = gen_dir / f"xbox_{source.name}"
        n.build(outputs=generated, rule="xbox_source", inputs=source, implicit=[TOOLS_DIR / "xbox_sources.py"],
                variables={"kind": kind})
        add_object(generated, support_cflags)

    zlib_cflags = " ".join([*SUPPORT_FLAGS, *PORT_DATA_FLAGS, *ZLIB_DEFINES, "-w", f"-I{_quote(xdk / 'include')}"])
    for name in ZLIB_SOURCES:
        add_object(game / ZLIB_DIR / name, zlib_cflags)

    # internet play (the desktop builds' tunnel, joining only: port/xbox/src/
    # xbox_p2p.c is its platform layer), its sources as they are, with
    # port/xbox/p2p's headers in place of the Linux layer's
    p2p_cflags = " ".join([*SUPPORT_FLAGS, *PORT_DATA_FLAGS, players_flag, "-std=gnu11", f"-iquote {_quote(game)}", f"-I{_quote(PORT_DIR / 'p2p')}",
                           f"-I{_quote(game / LINUX_SRC)}", f"-iquote {_quote(game / PORT_LINUX_INCLUDE)}",
                           f"-I{_quote(game / KCP_DIR)}", f"-I{_quote(game / MONOCYPHER_DIR)}", f"-I{_quote(xdk / 'include')}"])
    # (what the map families ask of a map's name and version, not its downloads)
    add_object(unit("map_archive.c"),
               " ".join([*SUPPORT_FLAGS, *COLD_FLAGS, *PORT_DATA_FLAGS, players_flag, *ZLIB_DEFINES,
                         f"-include {_quote(PORT_DIR / 'include' / 'xbox_c99.h')}",
                         f"-iquote {_quote(game)}", f"-I{_quote(game / MONOCYPHER_DIR)}", f"-I{_quote(game / ZLIB_DIR)}",
                         f"-iquote {_quote(game / PORT_LINUX_INCLUDE)}", f"-I{_quote(xdk / 'include')}"]))
    # the Map Browser's work: the store's client, with the platform under it the SDK's
    browser_cflags = " ".join([*SUPPORT_FLAGS, *COLD_FLAGS, *PORT_DATA_FLAGS, "-std=gnu11", "-DNXDK", players_flag,
                               f"-include {_quote(PORT_DIR / 'include' / 'xbox_c99.h')}",
                               f"-I{_quote(PORT_DIR / 'browser')}", f"-iquote {_quote(game)}", f"-I{_quote(xdk / 'include')}"])
    for source in sorted((PORT_DIR / "browser").glob("*.c")):
        # (the store hears which build asks: "Warthog 0.8.1d")
        version_flags = [f'-DHALO_VERSION=\\"{version()}\\"'] if source.name == "http.c" else []
        add_object(source, " ".join([browser_cflags, *version_flags]), sorted((PORT_DIR / "browser").glob("*.h")))
    for name in P2P_SOURCES:
        source = unit(name)
        generated = gen_dir / "p2p" / source.name
        n.build(outputs=generated, rule="xbox_source", inputs=source, implicit=[TOOLS_DIR / "xbox_sources.py"],
                variables={"kind": "copy"})
        add_object(generated, " ".join([p2p_cflags, *(COLD_FLAGS if source.name in COLD_SOURCES else [])]),
                   sorted((PORT_DIR / "p2p").glob("*.h")))

    # Delta Peer: as internet play's sources, with the console's limits
    # (HALO_XBOX_CONSOLE), the C99 calls its C runtime lacks, and the port's
    # headers (delta.h, halo_port_limits.h) after the SDK's
    # (-Os: the console's 64 MB keeps every byte of its code)
    # (PROFILE carries console_profile_id: the identity file, else the link)
    delta_cflags = " ".join([p2p_cflags, "-Os", "-DHALO_XBOX_CONSOLE", "-DHALO_CONSOLE_DELTA", "-DHALO_CONSOLE_HTTPS",
                             "-DHALO_CONSOLE_PROFILE_ID", f'-DHALO_VERSION=\\"{version()}\\"', *console_https_flags(game),
                             f"-include {_quote(PORT_DIR / 'p2p' / 'xbox_stdio.h')}",
                             f"-idirafter {_quote(game / PORT_LINUX_INCLUDE)}"])
    for name in DELTA_SOURCES:
        source = unit(name)
        generated = gen_dir / "p2p" / source.name
        n.build(outputs=generated, rule="xbox_source", inputs=source, implicit=[TOOLS_DIR / "xbox_sources.py"],
                variables={"kind": "copy"})
        add_object(generated, delta_cflags, sorted((PORT_DIR / "p2p").glob("*.h")))

    # the settings (port/xbox/src/xbox_config.c): port_config.c as it is,
    # copied as internet play's are, with the console's headers first
    # (with what the console leaves out, include/halo_xbox_features.h, whose
    # settings leave its table too, and whether the developer tools are in)
    debug_tools_flags = [define for define in defines if define == "-DHALO_CONSOLE_DEBUG_TOOLS"]
    # (and the bots' settings in a build with them)
    bots_config_flags = ["-DHALO_MPBOTS=1"] if getattr(sln.args, "xbox_bots", False) else []
    config_cflags = " ".join([p2p_cflags, *COLD_FLAGS, "-DHALO_XBOX_CONSOLE", *debug_tools_flags, *bots_config_flags,
                              f"-include {_quote(PORT_DIR / 'include' / 'halo_xbox_features.h')}",
                              f"-I{_quote(game / TOMLC17_DIR)}"])
    # (without the help text of the settings the Xbox doesn't write, about
    # 40 KB: tools/xbox_sources.py's config)
    generated = gen_dir / "p2p" / CONFIG_SOURCE
    n.build(outputs=generated, rule="xbox_source", inputs=unit(CONFIG_SOURCE), implicit=[TOOLS_DIR / "xbox_sources.py"],
            variables={"kind": "config"})
    add_object(generated, config_cflags, [*sorted((PORT_DIR / "p2p").glob("*.h")),
                                          PORT_DIR / "include" / "halo_xbox_features.h"])
    add_object(game / TOMLC17_DIR / "tomlc17.c", " ".join([*SUPPORT_FLAGS, *PORT_DATA_FLAGS, *COLD_FLAGS, "-std=gnu11", "-w", "-include",
                                                           _quote(PORT_DIR / "include" / "xbox_c99.h"),
                                                           f"-I{_quote(xdk / 'include')}"]),
               [PORT_DIR / "include" / "xbox_c99.h"])

    # HTTPS (port/xbox/src/xbox_https.c): the game's shared client and Mbed
    # TLS with the consoles' configuration (the game's docs/console-https.md),
    # built for size
    https_cflags = " ".join([*SUPPORT_FLAGS, *COLD_FLAGS, "-std=gnu11", "-w", "-include",
                             _quote(PORT_DIR / "include" / "xbox_c99.h"), *console_https_flags(game, windows_crt=True),
                             f"-I{_quote(xdk / 'include')}"])
    for source in console_https_sources():
        add_object(game / source, https_cflags, [PORT_DIR / "include" / "xbox_c99.h"])

    # (the bots' units last: an inline function another unit has too is
    # taken from that one, outside the bots' sections, which
    # tools/xbox_bots_sections.py checks)
    bots = getattr(sln.args, "xbox_bots", False)
    if bots:
        objects = [obj for obj in objects if obj.name[:-len(".c.obj")] + ".c" not in BOTS_SOURCES] + \
            [obj for obj in objects if obj.name[:-len(".c.obj")] + ".c" in BOTS_SOURCES]
    n.build(
        outputs=exe,
        rule="xbox_lld",
        inputs=objects,
        implicit=[d3d8],
        implicit_outputs=[build_dir / "halo.map"],
        variables={
            "ldflags": " ".join([*LINK_FLAGS, *(BOTS_LINK_FLAGS if bots else []), *ALTERNATE_NAMES,
                                 f"/libpath:{_quote(xdk / 'lib')}"]),
            "map": _quote(build_dir / "halo.map"),
            "libs": " ".join([_quote(d3d8), *LIBRARIES]),
        },
    )
    n.build(outputs=xbe, rule="xbox_cxbe", inputs=exe,
            implicit=[cxbe, PORT_DIR / "art" / "TitleImage.xbx", PORT_DIR / "art" / "SaveImage.xbx",
                      *([TOOLS_DIR / "xbox_bots_sections.py"] if bots else [])],
            variables={"bots": f" && $python {_quote(TOOLS_DIR / 'xbox_bots_sections.py')} {_quote(xbe)} "
                               f"{_quote(build_dir / 'halo.map')}" if bots else ""})
    n.build(outputs="xbox", rule="phony", inputs=xbe)
    n.newline()
