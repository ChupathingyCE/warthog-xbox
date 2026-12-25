/*
XBOX_HOST_STATUS.C

Hosting online on the console: what the game's server says of its game
(p2p_set_game_listing, each frame; the desktop builds' p2p_lobby.c, which
the console does without, takes it there), the game handed to the game
list (src/xbox_host_list.c) while it is hosted for the internet, and the
line the host's lobby shows while it waits for its first player
(console_host_status_text, HALO_CONSOLE_HOST_STATUS: the game's
ui_widget_game_data_input_functions.c): who can join it.

A game hosted from the menus (System Link's new game, a multiplayer game;
ONLINE CO-OP, a co-op game) with internet play on (console.bypass_security,
which network.online follows) is listed for everyone unless
network.list_hosted_games is false in D:\config.toml: the console can't
show or hand out an invite, so a game that isn't listed is for System Link
alone. A game hosted for the internet takes 8 players at most, the host
and 7 (console_host_online, the game's HALO_CONSOLE_ONLINE_HOST_PLAYERS),
and a co-op game 4; one for System Link alone takes the console's 16.
*/

#include "cseries/cseries.h"
#include "networking/network_game_globals.h"
#include "networking/network_game_manager.h"

#include <stdio.h>
#include <string.h>

#include "port/linux/src/p2p.h"
#include "port/linux/src/port_config.h"

#include "../include/xbox_host_list.h"

int snprintf(char *buffer, size_t size, const char *format, ...);
void platform_log(const char *format, ...);
unsigned long xbox_memory_free(void);
int delta_legacy_announce(void);
unsigned int title_advertised_version(unsigned int version);
void xbox_game_list_host_frame(void);
void xbox_game_list_stop(void);

/* the listing, as the game's server last told it (the main thread's) */
static struct
{
	int told;
	char name[48];
	char map[40];
	char gametype[32];
	int engine;
	int open;
	int teams;
} listing;

void p2p_set_hosting_public(int public)
{
	/* (network.host_public and a co-op game's network.coop_public are not
	the console's settings: the console lists by network.list_hosted_games,
	above) */
	(void)public;
}

void p2p_set_game_listing(const char *name, const char *map, const char *gametype, int engine_type, int open,
	int in_progress, int has_teams)
{
	(void)in_progress;
	snprintf(listing.name, sizeof(listing.name), "%s", name ? name : "");
	snprintf(listing.map, sizeof(listing.map), "%s", map ? map : "");
	snprintf(listing.gametype, sizeof(listing.gametype), "%s", gametype ? gametype : "");
	listing.engine = engine_type;
	listing.open = open;
	listing.teams = has_teams != 0;
	listing.told = 1;
}

/* whether the games this console hosts are for the internet too: internet
play on, and its games listed. The game's server asks as it sets a game up
(HALO_CONSOLE_ONLINE_HOST_PLAYERS: such a game takes 8 players at most) */
boolean console_host_online(
	void)
{
	return config_boolean("network.online") && config_boolean("network.list_hosted_games");
}

/* a game this console hosts over the network, multiplayer or co-op (not
split screen's own) */
static boolean hosting_network_game(
	void)
{
	return global_network_game_server_get() && !network_game_is_splitscreen_local();
}

/* the game this console hosts for the internet, as the list takes it;
FALSE: none */
static boolean hosted_game(
	struct xbox_hosted_game *hosted)
{
	struct network_game *game;
	char link[128];
	char const *digits;

	if (!global_network_game_server_get())
	{
		/* (the next game's server tells its own) */
		listing.told = 0;
		return FALSE;
	}
	if (!hosting_network_game() || !listing.told || !listing.map[0])
		return FALSE;
	/* (hosted for the LAN alone, p2p_set_hosting_allowed, has no invite) */
	if (!config_boolean("network.online") || !p2p_invite_link(link, sizeof(link)))
		return FALSE;
	digits = p2p_invite_link_digits(link);
	game = network_game_get_game();
	if (!digits || !*digits || !game)
		return FALSE;
	memset(hosted, 0, sizeof(*hosted));
	snprintf(hosted->invite, sizeof(hosted->invite), "%s", digits);
	snprintf(hosted->name, sizeof(hosted->name), "%s", listing.name[0] ? listing.name : "Xbox");
	snprintf(hosted->map, sizeof(hosted->map), "%s", listing.map);
	snprintf(hosted->gametype, sizeof(hosted->gametype), "%s", listing.gametype);
	hosted->engine = listing.engine;
	hosted->players = game->player_count;
	hosted->maximum_players = game->maximum_players;
	hosted->open = listing.open;
	hosted->teams = listing.teams;
	hosted->version = title_advertised_version((unsigned int)delta_legacy_announce());
	return TRUE;
}

/* debug.txt's lines for a game hosted over the network: how many players
it takes and for whom, once a game and when its most players change; and
the memory free as its players come and go (a 64 MB console's margin) */
static void log_hosting(
	void)
{
	static int logged_maximum, logged_players = -1;
	struct network_game *game = hosting_network_game() ? network_game_get_game() : NULL;
	int maximum = game ? game->maximum_players : 0;
	int players = game ? game->player_count : -1;

	if (maximum != logged_maximum)
	{
		logged_maximum = maximum;
		if (maximum)
		{
			platform_log("hosting: a game of %d players at most, %s", maximum,
				console_host_online() ? "for the internet too (listed online)" :
				config_boolean("network.online") ? "for System Link (network.list_hosted_games is off)" :
				"for System Link (internet play is off)");
		}
	}
	if (players != logged_players)
	{
		logged_players = players;
		if (players >= 0)
			platform_log("hosting: %d of %d players, %lu KB free", players, maximum, xbox_memory_free() / 1024);
	}
#ifdef XBOX_HOST_MEASURE
	/* (a measuring build's: the memory free while hosting, every 10 seconds) */
	{
		static unsigned long frames;

		if (game && !(++frames % 300))
			platform_log("hosting: measure: %d of %d players, %lu KB free", players, maximum, xbox_memory_free() / 1024);
	}
#endif
}

/* (xbox_game_list.c's xbox_game_list_update, each main loop) */
void xbox_game_list_host_frame(
	void)
{
	struct xbox_hosted_game hosted;
	boolean listed = config_boolean("network.list_hosted_games") && hosted_game(&hosted);

	log_hosting();
	/* (a game list still being fetched gives its thread's stack back
	sooner: the hosted game's announcements need the room) */
	if (hosting_network_game())
		xbox_game_list_stop();
	xbox_host_list_update(listed ? &hosted : NULL);
}

/* the host's lobby line while it waits for players: who can join it. NULL
for none (not a game this console hosts over the network). The
Xbox's status box shows about 13 letters: "Online is off" (internet play
off: System Link only), "No internet", "Not listed" (network.list_hosted_games
off), "Can't list it", "Low memory", "Strict NAT" (listed, but players
behind some routers can't reach this one) */
wchar_t const *console_host_status_text(
	void)
{
	struct p2p_reach reach;
	char link[128];

	if (!hosting_network_game())
		return NULL;
	if (!config_boolean("network.online"))
		return L"Online is off";
	/* (no way out: a network of consoles alone, where the tunnel gets no
	invite and its look never settles; or the look over with no answer) */
	if (!xbox_host_list_route() || (p2p_hosting_reach(&reach) && reach.settled && !reach.stun_answers))
		return L"No internet";
	if (!p2p_invite_link(link, sizeof(link)) || !p2p_hosting_reach(&reach) || !reach.settled)
		return L"Checking...";
	if (!config_boolean("network.list_hosted_games"))
		return L"Not listed";
	switch (xbox_host_list_state())
	{
	case XBOX_HOST_LIST_LISTED:
		return reach.strict ? L"Strict NAT" : L"Listed online";
	case XBOX_HOST_LIST_FAILED:
		return L"Can't list it";
	case XBOX_HOST_LIST_NO_MEMORY:
		return L"Low memory";
	default:
		return L"Listing...";
	}
}
