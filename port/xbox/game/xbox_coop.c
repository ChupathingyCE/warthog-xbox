/*
XBOX_COOP.C

Network co-op on the original Xbox: the desktop builds' co-op layer
(port/linux/game/network_coop.c, network_actors.c, coop_enemies.c,
coop_scripts.c, coop_spectate.c) is built for the console (build.py), which
hosts the campaign from the Multiplayer menu's ONLINE CO-OP and joins co-op
games from System Link and ONLINE GAMES. A co-op game takes 4 players at
most on the console (HALO_CONSOLE_COOP_PLAYERS, for a 64 MB console's
memory): a game it hosts takes no more, and it leaves a co-op game that
grows past 4 (network_client_message_handler.c), which these tell apart.

From October 6 to December 2026 the console built none of it, and left
co-op games out of its lists.
*/

#include "cseries.h"
#include "game/game_engine.h"

int xbox_coop_name(wchar_t const *description);

/* ---------- a co-op game, as the console tells one */

/* a host's game is co-op if it has no game engine (a co-op round's
variant is empty: network_server_manager.c's
network_game_server_cooperative_round) */
boolean xbox_coop_game(
	long engine_type)
{
	return engine_type == game_engine_none;
}

/* whether a host's settings record is co-op: no game engine and a variant
the host names "Co-op" (network_server_manager.c; other builds' hosts add
the difficulty, "Co-op Heroic"). A record with no engine and no such name is
a multiplayer game between rounds (the dedicated server's postgame and
pregame records), not co-op */
boolean xbox_coop_variant(
	long engine_type,
	wchar_t const *description)
{
	return xbox_coop_game(engine_type) && xbox_coop_name(description);
}
