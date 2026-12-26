#!/bin/sh
# The console's game list code on the host (port/xbox/src/xbox_game_list_*.c),
# under AddressSanitizer and UndefinedBehaviorSanitizer:
#
#   port/xbox/tests/run.sh               the parsers', the screen's words', the
#                                        settings record and game type state
#                                        layouts', console.join's and the memory
#                                        class's, XLink's, the log tags', the
#                                        co-op names', the video modes' and
#                                        the sound's mix bins' and snprintf's
#                                        tests, which hosts it joins,
#                                        tools/xbox_package.py's
#                                        devkit flag,
#                                        the console's config.toml, and 200,000
#                                        mutations
#   port/xbox/tests/run.sh --fuzz 300    and libFuzzer for 300 seconds (LLVM's clang)
#   port/xbox/tests/run.sh --fetch       and the fetch of the real list, over the
#                                        host's sockets (warthog.milenko.org)
#   port/xbox/tests/run.sh --xbox        and the Xbox build's own checks
#                                        (xbox_check.sh: va_start, formats, image base)
#
# CC picks the compiler (default: Homebrew's clang if there, else cc). The
# binaries and libFuzzer's corpus go to build/xbox-tests. Run from this
# repository, with the game in chupathingyce/ (git submodule update --init;
# GAME names another checkout of it).
set -e
cd "$(dirname "$0")/../../.."
G=${GAME:-chupathingyce}
if [ ! -f "$G/port/linux/src/port_config.c" ]; then
	echo "$0: the game is not in $G (git submodule update --init, or GAME=DIR)" >&2
	exit 2
fi
if [ -z "$CC" ]; then
	CC=cc
	[ -x /opt/homebrew/opt/llvm/bin/clang ] && CC=/opt/homebrew/opt/llvm/bin/clang
fi
OUT=build/xbox-tests
SAN="-g -O1 -fsanitize=address,undefined -fno-sanitize-recover=undefined"
SRC=port/xbox/src
mkdir -p "$OUT"
echo 'int main(void) { return 0; }' > "$OUT/probe32.c"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN -c $SRC/xbox_game_list_parse.c -o "$OUT/parse.o"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN -c $SRC/xbox_game_list_text.c -o "$OUT/text.o"
$CC -Wall -Wextra $SAN -I$G/port/linux/src port/xbox/tests/game_list_test.c "$OUT/parse.o" "$OUT/text.o" -o "$OUT/game_list_test"
"$OUT/game_list_test" 200000
# (with network.online off the list's request starts no fetch: it reads the
# setting before it makes the fetch's thread, and ONLINE GAMES says so)
awk '/^void xbox_game_list_request/ { inside = 1 } inside && /config_boolean\("network.online"\)/ { asked = NR }
	inside && /CreateThread/ { fetch = NR } inside && /^}/ { exit }
	END { exit !(asked && fetch && asked < fetch) }' $SRC/xbox_game_list.c ||
	{ echo "game list: the request does not read network.online before it fetches"; exit 1; }
grep -q 'XBOX_GAME_LIST_OFF ? "Internet play is off."' port/xbox/game/xbox_browser_screen.c ||
	{ echo "game list: ONLINE GAMES does not say that internet play is off"; exit 1; }
# (the fetch asks game_list_after_https before it asks the plain list, and
# has no "refused for the rest of the run" switch to plain HTTP)
grep -q 'game_list_after_https(1)' $SRC/xbox_game_list.c && ! grep -q 'plain HTTP for the rest' $SRC/xbox_game_list.c ||
	{ echo "game list: a server refused over HTTPS must end the fetch"; exit 1; }
# the map browser's picture reader: a picture larger than its data, or than
# DXT_MAXIMUM_SIDE a side, is not read (-m32: the console's 32-bit sizes, where
# the compiler can)
M32=-m32
$CC $M32 $SAN "$OUT/probe32.c" -o "$OUT/probe32" 2>/dev/null || M32=
$CC -Wall -Wextra $SAN $M32 port/xbox/tests/dxt_test.c port/xbox/browser/dxt.c -o "$OUT/dxt_test"
"$OUT/dxt_test"
# (every build asks the list for the games of up to its own players: a
# stock build of 16 too, or it gets games of 32 it would leave)
for players in 16 32; do
	printf '#include "port/xbox/include/xbox_game_list.h"\nGAME_LIST_PATH\n' |
		$CC -E -P -DHALO_CONSOLE_PLAYERS=$players -x c - | grep -qF "players=\" \"$players\"" ||
		{ echo "game list path: no players=$players"; exit 1; }
	# (and for the co-op games: without coop=1 the list sends none)
	printf '#include "port/xbox/include/xbox_game_list.h"\nGAME_LIST_PATH\n' |
		$CC -E -P -DHALO_CONSOLE_PLAYERS=$players -x c - | grep -qF "?coop=1&" ||
		{ echo "game list path: no coop=1"; exit 1; }
done
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN -iquote "$G" port/xbox/tests/network_game_layout_test.c \
	$G/port/linux/game/network_game_layout.c -o "$OUT/network_game_layout_test"
$CC -std=c99 -pedantic -Wall -Wextra -Werror $SAN -iquote "$G" port/xbox/tests/network_rules_console_test.c \
	$G/port/linux/game/network_rules.c -o "$OUT/network_rules_console_test"
"$OUT/network_rules_console_test"
python3 port/xbox/tests/network_keep_alive_test.py "$G"
"$OUT/network_game_layout_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/direct_join_test.c $SRC/xbox_direct_join.c \
	-o "$OUT/direct_join_test"
"$OUT/direct_join_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/memory_test.c $SRC/xbox_memory.c \
	-o "$OUT/memory_test"
"$OUT/memory_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/xlink_test.c $SRC/xbox_xlink.c -o "$OUT/xlink_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/log_tag_test.c $SRC/xbox_log_tag.c \
	-o "$OUT/log_tag_test"
"$OUT/log_tag_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/screen_test.c $SRC/xbox_screen_mode.c \
	-o "$OUT/screen_test"
"$OUT/screen_test"
"$OUT/xlink_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/coop_name_test.c $SRC/xbox_coop_name.c \
	-o "$OUT/coop_name_test"
"$OUT/coop_name_test"
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN port/xbox/tests/mix_bins_test.c $SRC/xbox_mix_bins.c \
	-o "$OUT/mix_bins_test"
# a Custom Edition map's download stops at the size its list gave (ce.h's
# ce_download_fits, asked by ce.c before each piece is written)
$CC -Wall -Wextra $SAN port/xbox/tests/download_bound_test.c -o "$OUT/download_bound_test"
"$OUT/download_bound_test"
awk '/^static int download_body/ { inside = 1 } inside && /ce_download_fits/ { asked = NR }
	inside && /fwrite/ { written = NR } inside && /^}/ { exit }
	END { exit !(asked && written && asked < written) }' port/xbox/browser/ce.c ||
	{ echo "map browser: a download is not checked against its listed size before it is written"; exit 1; }
"$OUT/mix_bins_test"
# (the console's snprintf under its own names, beside the host's)
$CC -std=c99 -pedantic -Wall -Wextra -Werror $SAN -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=0 \
	-Dvsnprintf=xbox_vsnprintf -Dsnprintf=xbox_snprintf -include port/xbox/tests/printf_crt.h \
	-c $SRC/xbox_printf.c -o "$OUT/printf.o"
$CC -std=c99 -Wall -Wextra -Werror $SAN port/xbox/tests/printf_test.c "$OUT/printf.o" -o "$OUT/printf_test"
"$OUT/printf_test"
python3 port/xbox/tests/package_test.py
python3 port/xbox/tests/easy_build_test.py
# the size and memory baselines' checks (tools/xbox_size.py), and the
# baselines themselves still read
python3 port/xbox/tests/size_test.py > "$OUT/size_test.txt" 2>&1 || { cat "$OUT/size_test.txt"; exit 1; }
python3 -c 'import json, sys; json.load(open(sys.argv[1]))["sections"]' baseline/xbox-size.json
# two builds' objects compared (tools/xbox_objcmp.py), on made-up objects
python3 port/xbox/tests/objcmp_test.py > "$OUT/objcmp_test.txt" 2>&1 || { cat "$OUT/objcmp_test.txt"; exit 1; }
# D:\config.toml: port_config.c as the console builds it, beside a stand-in
# for its platform.h, run in a folder where "d:\config.toml" is a name
# (and the help of the settings the Xbox doesn't write left out, as
# tools/xbox_sources.py's config makes it for the build: the file it writes
# is the same as the whole source's, checked below)
rm -rf "$OUT/config"
mkdir -p "$OUT/config/run" "$OUT/config/whole/run"
python3 tools/xbox_sources.py config $G/port/linux/src/port_config.c "$OUT/config/port_config.c"
cp $G/port/linux/src/port_config.c "$OUT/config/whole/port_config.c"
cp port/xbox/tests/config_platform.h "$OUT/config/platform.h"
cp port/xbox/tests/config_platform.h "$OUT/config/whole/platform.h"
cp $G/port/linux/include/halo_port_limits.h $G/port/linux/include/halo_port_capacity.h \
	$G/port/linux/include/halo_port_features.h $G/port/linux/include/halo_console_memory.h \
	$G/port/linux/include/halo_console_features.h "$OUT/config/"
# (the headers those include that the stand-in doesn't change are the
# game's own, found after these: -idirafter)
# (the parser itself without the sanitizers: its offsetof by a null pointer
# is undefined behavior they report, which every compiler takes as meant)
$CC -std=gnu11 -O1 -w -c $G/port/third_party/tomlc17/tomlc17.c -o "$OUT/config/tomlc17.o"
# (with what the console leaves out, as port/xbox/build.py builds it)
$CC -std=gnu11 -Wall -Wextra -Werror $SAN -DHALO_XBOX_CONSOLE -DHALO_CONSOLE_PLAYERS=16 \
	-include port/xbox/include/halo_xbox_features.h \
	-I$G/port/linux/src -I$G/port/third_party/tomlc17 -idirafter $G/port/linux/include \
	port/xbox/tests/config_test.c "$OUT/config/port_config.c" "$OUT/config/tomlc17.o" -o "$OUT/config/config_test"
(cd "$OUT/config/run" && ../config_test new && ../config_test given)
cp "$OUT"/config/halo_*.h "$OUT/config/whole/"
$CC -std=gnu11 -w -DHALO_XBOX_CONSOLE -DHALO_CONSOLE_PLAYERS=16 \
	-include port/xbox/include/halo_xbox_features.h \
	-I$G/port/linux/src -I$G/port/third_party/tomlc17 -idirafter $G/port/linux/include \
	port/xbox/tests/config_test.c "$OUT/config/whole/port_config.c" "$OUT/config/tomlc17.o" \
	-o "$OUT/config/whole/config_test"
(cd "$OUT/config/whole/run" && ../config_test new > /dev/null && ../config_test given > /dev/null)
cmp "$OUT/config/run/d:\config.toml" "$OUT/config/whole/run/d:\config.toml" ||
	{ echo "config: the console's config.toml differs without the help it leaves out"; exit 1; }
echo "config: the console's config.toml is the same without the help it leaves out"
# (after the compare: these write their own config.toml)
(cd "$OUT/config/run" && ../config_test wide_named && ../config_test wide_commented && \
	../config_test secure_named && ../config_test secure_commented && ../config_test keys)
# the console's player identity (D:\game_list_player.key)
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN -c $SRC/xbox_player_key.c -o "$OUT/player_key.o"
$CC -std=gnu11 -Wall -Wextra -Werror $SAN port/xbox/tests/player_key_test.c "$OUT/player_key.o" \
	-o "$OUT/player_key_test"
(cd "$OUT" && ./player_key_test)
# the console's Delta Peer client (HALO_XBOX_CONSOLE, at the Xbox's 16 players: its
# 17 machines, no table room)
$CC -std=gnu11 -Wall -Wextra -Werror $SAN -DHALO_XBOX_CONSOLE -DHALO_CONSOLE_PLAYERS=16 -DHALO_CONSOLE_DELTA \
	-I$G/port/linux/src -I$G/port/third_party/monocypher \
	-idirafter $G/port/linux/include port/xbox/tests/delta_console_test.c $G/port/linux/src/delta_peer.c $G/port/linux/src/delta_chat.c \
	$G/port/linux/src/delta_wire.c $G/port/third_party/monocypher/monocypher.c \
	$G/port/third_party/monocypher/monocypher-ed25519.c -o "$OUT/delta_console_test"
"$OUT/delta_console_test"
# which hosts the console joins: a Delta host by its wire and range, whatever
# number it announces (delta_compat.c as the console builds it), and the
# game's join check on the console's gates
$CC -std=c89 -pedantic -Wall -Wextra -Werror $SAN -DHALO_XBOX_CONSOLE -DHALO_CONSOLE_PLAYERS=16 -DHALO_CONSOLE_DELTA \
	-I$G/port/linux/src -idirafter $G/port/linux/include port/xbox/tests/delta_join_test.c \
	$G/port/linux/src/delta_compat.c -o "$OUT/delta_join_test"
"$OUT/delta_join_test"
grep -q '^#if defined(HALO_GAME_BROWSER) || defined(HALO_CONSOLE_DELTA) || defined(HALO_CONSOLE_ONLINE_GAMES)$' \
	$G/source/networking/network_client_manager.c || {
	echo "$0: the game's join check does not take the Delta wire path on the console" >&2
	exit 1
}
# the console's signed platform claim (p2p_crypto.c as the console builds it,
# beside empty stand-ins for the platform layer's headers)
rm -rf "$OUT/claim"
mkdir -p "$OUT/claim"
cp $G/port/linux/src/p2p_crypto.c "$OUT/claim/p2p_crypto.c"
printf 'void platform_log(const char *format, ...);\n' > "$OUT/claim/platform.h"
printf 'void posix_random_bytes(void *bytes, unsigned long size);\n' > "$OUT/claim/posix.h"
$CC -std=gnu11 -O1 -w -I$G/port/linux/src -I$G/port/third_party/monocypher -c "$OUT/claim/p2p_crypto.c" -o "$OUT/claim/p2p_crypto.o"
$CC -std=gnu11 -O1 -w -c $G/port/common/content/game/content_sha256.c -o "$OUT/claim/content_sha256.o"
$CC -std=gnu11 -Wall -Wextra -Werror $SAN -I$G/port/third_party/monocypher port/xbox/tests/claim_test.c \
	$SRC/xbox_claim.c $SRC/xbox_player_key.c "$OUT/claim/p2p_crypto.o" "$OUT/claim/content_sha256.o" $G/port/third_party/monocypher/monocypher.c \
	$G/port/third_party/monocypher/monocypher-ed25519.c -o "$OUT/claim_test"
"$OUT/claim_test"
# Link Profile asks the site over HTTPS, on a thread whose stack has room
# for the TLS session (xbox_console_link.c)
grep -q '^	link_https_request,$' $SRC/xbox_console_link.c &&
	grep -q '^#define LINK_STACK (64 \* 1024 + CONSOLE_HTTPS_STACK_SIZE)$' $SRC/xbox_console_link.c ||
	{ echo "Link Profile does not ask over HTTPS, or its thread has no room for it"; exit 1; }
# (the README's [tuning] table is the game's code's, when the game has the
# tool that makes it)
if [ -f "$G/tools/tuning_table.py" ]; then
	python3 "$G/tools/tuning_table.py" --xbox --check README.md
fi
while [ $# -gt 0 ]; do
	case "$1" in
	--fuzz)
		mkdir -p "$OUT/corpus"
		printf 'HTTP/1.0 200 OK\r\nContent-Length: 21\r\n\r\nwarthog-list 1 0\nend\n' > "$OUT/corpus/seed"
		$CC -g -O1 -fsanitize=fuzzer,address,undefined -fno-sanitize-recover=undefined \
			port/xbox/tests/game_list_fuzz.c $SRC/xbox_game_list_parse.c -o "$OUT/game_list_fuzz"
		"$OUT/game_list_fuzz" -max_len=65536 -max_total_time="$2" -print_final_stats=1 "$OUT/corpus"
		shift 2
		;;
	--fetch)
		$CC -Wall -Wextra $SAN port/xbox/tests/game_list_fetch_test.c $SRC/xbox_game_list_fetch.c \
			$SRC/xbox_game_list_parse.c -o "$OUT/game_list_fetch_test"
		"$OUT/game_list_fetch_test"
		shift
		;;
	--xbox)
		sh port/xbox/tests/xbox_check.sh
		shift
		;;
	*)
		echo "usage: $0 [--fuzz SECONDS] [--fetch] [--xbox]" >&2
		exit 2
		;;
	esac
done
