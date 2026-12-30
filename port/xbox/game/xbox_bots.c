/*
XBOX_BOTS.C

The multiplayer bots on a host (--xbox-bots: the game's mpbots, port/common/
modes/mpbots/game, and its map navigation, port/linux/game/ai_nav.c, as the
desktop builds play them), in XBE sections the console loads only while it
hosts a game with bots (include/bots/xbox_bots_section.h). Only a console
of 128 MB or more takes them: one that hosts with mpbots.count above 0 takes
the bots' code and tables while the game lasts, and gives them back when it
ends. A stock 64 MB console never loads them (no room for the map's
navigation with a 32 player build): its host's lobby says so in a box, and
the game is played without bots.

The searches for the bots' paths run in the tick (include/bots/pthread.h:
no helper thread), as the desktop's do with HALO_MPBOT_THREAD=0.

With them, what they ask that the console's build leaves out: a clock in
microseconds, and the Shadowrun prototype's buy menu, which the console does
not build (game/xbox_shadowrun_left_out.c: the mode is never on).
*/

#ifdef HALO_CONSOLE_MPBOTS

#include "cseries.h"
#include "game/game_engine.h"
#include "networking/network_game_globals.h"

#include <string.h>

struct player_action;

long config_integer(const char *name);
unsigned long config_changes(void);
void platform_log(char const *format, ...);

/* the bots' entry points in their sections (xbox_bots_section.h) */
void xbox_bots_section_initialize_for_new_map(void);
void xbox_bots_section_dispose_from_old_map(void);
void xbox_bots_section_update_actions(struct player_action *actions);
void xbox_bots_section_lobby_update(void);
void xbox_bots_section_damage_dealt(long owner_player_index, long victim_player_index, real *damage);
void mpbots_console_release(void);

/* the kernel's: a section of the running XBE, loaded and let go (its pages
taken and given back) */
__declspec(dllimport) long __stdcall XeLoadSection(void *section);
__declspec(dllimport) long __stdcall XeUnloadSection(void *section);
__declspec(dllimport) unsigned __int64 __stdcall KeQueryPerformanceCounter(void);
__declspec(dllimport) unsigned __int64 __stdcall KeQueryPerformanceFrequency(void);

/* ---------- the sections */

enum
{
	/* (the XBE's header, where the title is loaded, and in it the section
	headers' count and address; a section header's size, and in it its
	name's address) */
	_xbe_header_address = 0x10000,
	_xbe_section_count_offset = 0x11C,
	_xbe_section_headers_offset = 0x120,
	_xbe_section_header_size = 0x38,
	_xbe_section_size_offset = 0x8,
	_xbe_section_name_offset = 0x14
};

/* what a host needs free besides the sections themselves: the bots' path
search (80 KB) and the map's navigation on the heap, with the room the
game's map takes as it starts (about 250 KB on Blood Gulch). A stock 64 MB
console of a 32 player build has about 800 KB at the menus: not enough */
#define XBOX_BOTS_HEADROOM (1024UL * 1024UL)

unsigned long xbox_memory_free(void);
int xbox_memory_class(void);
void display_error_text_deferred(wchar_t const *text, short local_player_index);

/* (xbox_memory.h's 128 MB class) */
#define XBOX_BOTS_MEMORY_CLASS 128

static char const *const xbox_bots_section_names[] = { "XBOTS", "XBOTSB" };

static struct
{
	boolean loaded;
	/* (a load that failed: said once, tried again only for another game) */
	boolean failed;
	struct network_game_server *failed_server;
} xbox_bots;

static unsigned char *xbox_bots_section_header(
	char const *name)
{
	unsigned char const *header = (unsigned char const *)_xbe_header_address;
	unsigned long count = *(unsigned long const *)(header + _xbe_section_count_offset);
	unsigned char *sections = *(unsigned char *const *)(header + _xbe_section_headers_offset);
	unsigned long index;

	for (index = 0; index < count; index++)
	{
		unsigned char *section = sections + index * _xbe_section_header_size;

		if (!strcmp(*(char const *const *)(section + _xbe_section_name_offset), name))
			return section;
	}
	return NULL;
}

static boolean xbox_bots_load(void)
{
	unsigned long needed = XBOX_BOTS_HEADROOM, free_now = xbox_memory_free();
	long index;

	if (xbox_memory_class() < XBOX_BOTS_MEMORY_CLASS)
	{
		/* (once for each game hosted: xbox_bots.failed) */
		platform_log("bots: a %d MB console: bots need 128 MB, none in this game", xbox_memory_class());
		display_error_text_deferred(L"Bots need a 128 MB console.", -1);
		return FALSE;
	}
	for (index = 0; index < NUMBEROF(xbox_bots_section_names); index++)
	{
		unsigned char const *section = xbox_bots_section_header(xbox_bots_section_names[index]);

		if (section)
			needed += *(unsigned long const *)(section + _xbe_section_size_offset);
	}
	if (free_now < needed)
	{
		platform_log("bots: %lu KB free, %lu KB needed: no bots on this console", free_now >> 10, needed >> 10);
		return FALSE;
	}

	for (index = 0; index < NUMBEROF(xbox_bots_section_names); index++)
	{
		unsigned char *section = xbox_bots_section_header(xbox_bots_section_names[index]);
		long status = section ? XeLoadSection(section) : -1;

		if (status < 0)
		{
			platform_log("bots: the section %s could not be loaded (%08lx); no bots in this game",
				xbox_bots_section_names[index], (unsigned long)status);
			while (--index >= 0)
				XeUnloadSection(xbox_bots_section_header(xbox_bots_section_names[index]));
			return FALSE;
		}
	}
	xbox_bots.loaded = TRUE;
	/* (their tables as a new map's: a bot's indexes start as NONE) */
	xbox_bots_section_initialize_for_new_map();
	platform_log("bots: loaded for this game");
	return TRUE;
}

static void xbox_bots_unload(void)
{
	long index;

	/* (the map's navigation and the path search, on the heap, freed first) */
	xbox_bots_section_dispose_from_old_map();
	mpbots_console_release();
	xbox_bots.loaded = FALSE;
	for (index = NUMBEROF(xbox_bots_section_names) - 1; index >= 0; index--)
	{
		unsigned char *section = xbox_bots_section_header(xbox_bots_section_names[index]);

		if (section)
			XeUnloadSection(section);
	}
	platform_log("bots: let go: the game is over");
}

/* ---------- the game's calls */

void mpbots_lobby_update(void)
{
	struct network_game_server *server = global_network_game_server_get();

	if (!xbox_bots.loaded)
	{
		/* (only a host, with bots asked for) */
		if (!server || config_integer("mpbots.count") <= 0)
		{
			xbox_bots.failed = FALSE;
			return;
		}
		if (xbox_bots.failed && server == xbox_bots.failed_server)
			return;
		if (!xbox_bots_load())
		{
			xbox_bots.failed = TRUE;
			xbox_bots.failed_server = server;
			return;
		}
	}
	xbox_bots_section_lobby_update();
	/* (no game hosted and none being played: the bots let go) */
	if (!server && !game_engine_running())
		xbox_bots_unload();
}

void mpbots_initialize_for_new_map(void)
{
	if (xbox_bots.loaded)
		xbox_bots_section_initialize_for_new_map();
}

void mpbots_dispose_from_old_map(void)
{
	if (xbox_bots.loaded)
		xbox_bots_section_dispose_from_old_map();
}

void mpbots_update_actions(struct player_action *actions)
{
	if (xbox_bots.loaded)
		xbox_bots_section_update_actions(actions);
}

void mpbots_damage_dealt(long owner_player_index, long victim_player_index, real *damage)
{
	if (xbox_bots.loaded)
		xbox_bots_section_damage_dealt(owner_player_index, victim_player_index, damage);
}

/* ---------- what the bots ask of the console */

/* the kernel's performance counter, in microseconds (the bots' timings) */
unsigned long long platform_microseconds(void)
{
	static unsigned __int64 frequency;
	unsigned __int64 now = KeQueryPerformanceCounter();

	if (!frequency)
		frequency = KeQueryPerformanceFrequency();
	if (!frequency)
		return 0;
	return now / frequency * 1000000ULL + now % frequency * 1000000ULL / frequency;
}

/* (the Shadowrun prototype's buy menu: never on here) */
void shadowrun_buy_menu_bot_update(long player_index)
{
	(void)player_index;
}

#endif
