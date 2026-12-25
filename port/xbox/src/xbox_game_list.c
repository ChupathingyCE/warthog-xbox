/*
XBOX_GAME_LIST.C

The game list on the console (xbox_game_list.h): once the game's network is
up (transport_initialize), a thread of its own fetches GET
/v1/console/games over HTTPS from stats.chupathingy.org (xbox_https.c, the
site's key pinned), or, when the site is not reached that way, over plain
HTTP from the list's host, and parses it (a key or a name refused ends the
fetch: no list is taken from a server that did not pass the check); the main loop then takes it (xbox_game_list_get) for the
Multiplayer menu's ONLINE GAMES (port/xbox/game/xbox_browser_screen.c),
which asks again on X, and logs it to debug.txt. Nothing waits on it: the
game goes on as if there were no list. Joining comes later (the top level
README, "Online Games on the Xbox").

No address is ever logged: the host's name, or "console.game_list_server's"
(D:\config.toml), only.

The same thread then fetches the signed legacy table when it is due
(xbox_https_table_refresh), so its stack has room for HTTPS.
*/

#include <xtl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../include/xbox_config.h"
#include "../include/xbox_game_list.h"
#include "../include/xbox_https.h"
#include "../include/xbox_stack.h"
#include "port/console/https/console_https.h"
#include "port/linux/include/delta.h"
#include "port/linux/src/port_config.h"

ULONG __cdecl DbgPrint(PCSTR format, ...);
void xbox_memory_heap_allocation(const char *file, long line, unsigned long size, const void *address);
int snprintf(char *buffer, size_t size, const char *format, ...);
/* the game's (cseries/errors.c, bungie_net/network/transport_endpoint_set_winsock.c) */
void error(short priority, const char *format, ...);
extern unsigned char transport_initialized;
/* game/xbox_host_status.c's: the console's own game on the list */
void xbox_game_list_host_frame(void);

#define ERROR_LOG 3 /* _error_log: debug.txt only */
#define NETWORK_WAIT 60000
#define FETCH_TIMEOUT 15000
#define ATTEMPTS 3
#define RETRY_WAIT 10000
#define LIST_THREAD_STACK (48 * 1024 + CONSOLE_HTTPS_STACK_SIZE + DELTA_REFRESH_STACK_SIZE)

enum
{
	_list_idle,
	_list_fetching,
	_list_done,
	_list_failed
};

/* the fetch's thread writes fetched, then the state (an interlocked store,
so the list is whole before it: set_state); the main thread takes it into shown once
the state is done, and only then may a new fetch start */
static volatile LONG list_state = _list_idle;
static int list_taken = 1;
/* (from the heap for a fetch alone, 16 KB, and given back once the main
thread has taken it: xbox_game_list_request, xbox_game_list_update) */
static struct game_list *fetched_list;
#define fetched (*fetched_list)
static int list_error;
/* the main thread's (xbox_game_list_stop): the fetch gives up at its next
step, its retries and what comes after the list left out */
static volatile LONG list_stopping;
static int list_status;
/* the list came over HTTPS; HTTPS was refused in this fetch (a key or a
name): the fetch ends, and the next one asks over HTTPS again */
static int list_secure;
static int https_refused;
/* the main thread's (xbox_game_list_get): the last list that came, kept
while a refresh fails */
static struct game_list shown;
static int shown_lists;
static int shown_error;
static int shown_state = XBOX_GAME_LIST_NONE;
/* (whether the list being taken came over HTTPS: the fetch's thread writes
it before the state) */
static int shown_secure_next;

/* (a locked store: what was written before it is seen before it) */
static void set_state(LONG state)
{
	__atomic_store_n(&list_state, state, __ATOMIC_SEQ_CST);
}

/* the server to ask (xbox_game_list.h): the list's host, else
console.game_list_server's (or the old D:\game_list.txt's) */
int xbox_game_list_server(unsigned long *address, char *host, int host_size, unsigned short *port)
{
	char line[128];
	unsigned long size;

	snprintf(host, host_size, "%s", GAME_LIST_HOST);
	*port = GAME_LIST_PORT;
	if (game_list_resolve(GAME_LIST_HOST, address) == GAME_LIST_OK)
		return 1;
	size = xbox_config_line(GAME_LIST_FALLBACK_SETTING, GAME_LIST_FALLBACK_FILE, line, sizeof(line));
	if (!size)
	{
		DbgPrint("halo: game list: %s did not resolve, and there is no %s\n", GAME_LIST_HOST,
			GAME_LIST_FALLBACK_SETTING);
		return 0;
	}
	if (!game_list_parse_server(line, size, host, host_size, port))
	{
		DbgPrint("halo: game list: %s did not resolve, and %s is not a host or address\n", GAME_LIST_HOST,
			GAME_LIST_FALLBACK_SETTING);
		return 0;
	}
	if (game_list_resolve(host, address) != GAME_LIST_OK)
	{
		DbgPrint("halo: game list: neither %s nor %s's host resolved\n", GAME_LIST_HOST, GAME_LIST_FALLBACK_SETTING);
		return 0;
	}
	DbgPrint("halo: game list: %s did not resolve; using %s's server\n", GAME_LIST_HOST, GAME_LIST_FALLBACK_SETTING);
	/* (a dotted address: the request still names the list's host, which the
	server's virtual host answers to) */
	if (host[0] >= '0' && host[0] <= '9')
		snprintf(host, host_size, "%s", GAME_LIST_HOST);
	return 1;
}

/* the list over HTTPS from the site (its key pinned: docs/console-https.md):
GAME_LIST_OK and the list, or another result and the plain HTTP list is
asked instead */
static int fetch_https(char *buffer)
{
	struct game_list_response response;
	unsigned long received = 0;
	int result;

	result = console_https_request(CONSOLE_HTTPS_SITE, GAME_LIST_PATH, NULL, NULL, buffer, GAME_LIST_RESPONSE_SIZE,
		&received, FETCH_TIMEOUT);
	if (result != CONSOLE_HTTPS_OK)
	{
		/* (a key or a name refused: the server is not the list's as far as
		this console can tell, and no list is taken from it, over plain HTTP
		either) */
		https_refused = result == CONSOLE_HTTPS_ERROR_KEY || result == CONSOLE_HTTPS_ERROR_NAME;
		DbgPrint("halo: game list: HTTPS: %s; %s\n", console_https_error_string(result),
			https_refused ? "no list this time" : "asking over plain HTTP");
		return https_refused ? game_list_after_https(1) : GAME_LIST_ERROR_CONNECT;
	}
	result = game_list_parse_response(buffer, received, &response);
	if (result != GAME_LIST_OK)
		return result;
	list_status = response.status;
	if (response.status != 200)
	{
		DbgPrint("halo: game list: HTTPS: status %d; asking over plain HTTP\n", response.status);
		return GAME_LIST_ERROR_HTTP;
	}
	result = game_list_parse(response.body, response.body_size, &fetched);
	if (result == GAME_LIST_OK)
		list_secure = 1;
	return result;
}

static int fetch_once(char *buffer, int attempt)
{
	struct game_list_response response;
	unsigned long address, received;
	unsigned short port;
	char host[96];
	int result;

	list_status = 0;
	list_secure = 0;
	/* (HTTPS first, on each refresh's first try; a list that came over it
	ends the fetch, anything else falls back) */
	if (attempt == 1 && console_https_available())
	{
		https_refused = 0;
		result = fetch_https(buffer);
		if (result == GAME_LIST_OK || result == GAME_LIST_ERROR_FORMAT || result == GAME_LIST_ERROR_UNCHECKED)
			return result;
		list_status = 0;
	}
	if (https_refused)
		return game_list_after_https(1);
	if (!xbox_game_list_server(&address, host, sizeof(host), &port))
		return GAME_LIST_ERROR_RESOLVE;
	result = game_list_fetch(address, port, host, GAME_LIST_PATH, buffer, GAME_LIST_RESPONSE_SIZE, &received,
		FETCH_TIMEOUT);
	if (result != GAME_LIST_OK)
		return result;
	result = game_list_parse_response(buffer, received, &response);
	if (result != GAME_LIST_OK)
		return result;
	list_status = response.status;
	if (response.status != 200)
		return GAME_LIST_ERROR_HTTP;
	return game_list_parse(response.body, response.body_size, &fetched);
}

/* the Custom Edition games, on a console that plays them: the desktop list's, as the
console's own leaves them out. A failure leaves the list as it came */
#define CUSTOM_EDITION_LIST_PATH "/v1/games.txt?fields=23&coop=1"
#define CUSTOM_EDITION_LIST_SIZE (48 * 1024)
#define CUSTOM_EDITION_LIST_STACK_SIZE (24 * 1024)
/* (xbox_memory.c's: a Custom Edition tag cache made, its own or on 64 MB the Xbox's) */
extern int platform_ce_tag_cache_ready;
void platform_log(const char *format, ...);

static void fetch_custom_edition_games(void)
{
	char *buffer;
	struct game_list_response response;
	unsigned long received = 0;
	int result, parsed = -1, added = 0;
	char stack_buffer[CUSTOM_EDITION_LIST_STACK_SIZE];
	unsigned long size;

	if (!platform_ce_tag_cache_ready || https_refused || !console_https_available())
	{
		platform_log("game list: no Custom Edition games asked for (%s)", !platform_ce_tag_cache_ready ?
			"no Custom Edition tag cache" :
			https_refused ? "HTTPS refused" : "no HTTPS");
		return;
	}
	/* (a 64 MB console has no 48 KB of heap to spare: the list's thread's stack
	then, which has room beside the console list's buffer: LIST_THREAD_STACK) */
	buffer = (char *)malloc(CUSTOM_EDITION_LIST_SIZE);
	size = CUSTOM_EDITION_LIST_SIZE;
	if (!buffer)
	{
		buffer = stack_buffer;
		size = sizeof(stack_buffer);
	}
	memset(&response, 0, sizeof(response));
	result = console_https_request(CONSOLE_HTTPS_SITE, CUSTOM_EDITION_LIST_PATH, NULL, NULL, buffer, size,
		&received, FETCH_TIMEOUT);
	if (result == CONSOLE_HTTPS_OK)
		parsed = game_list_parse_response(buffer, received, &response);
	if (parsed == GAME_LIST_OK && response.status == 200)
		added = game_list_add_custom_edition(response.body, response.body_size, &fetched);
	platform_log("game list: Custom Edition games: %s, status %d, %lu bytes, %d added (%d in all)",
		result == CONSOLE_HTTPS_OK ? "ok" : console_https_error_string(result), response.status, received, added, fetched.count);
	if (buffer != stack_buffer)
		free(buffer);
}

static unsigned long __stdcall game_list_thread_body(void *parameter)
{
	/* (the stack's: the thread has no other use for it, and the heap has
	no 10 KB to spare on a 64 MB console while a game is open) */
	char buffer[GAME_LIST_RESPONSE_SIZE];
	unsigned long waited = 0;
	int attempt;
	int result = GAME_LIST_ERROR_CONNECT;

	(void)parameter;
	while (!transport_initialized && waited < NETWORK_WAIT && !list_stopping)
	{
		Sleep(500);
		waited += 500;
	}
	if (!transport_initialized)
	{
		DbgPrint("halo: game list: the network did not start; no list\n");
		list_error = GAME_LIST_ERROR_CONNECT;
		set_state(_list_failed);
		return 0;
	}
	xbox_https_start();
	DbgPrint("halo: game list: getting %s%s\n",
		console_https_available() ? "https://" CONSOLE_HTTPS_SITE : "http://" GAME_LIST_HOST, GAME_LIST_PATH);
	for (attempt = 1; attempt <= ATTEMPTS && !list_stopping; attempt++)
	{
		result = fetch_once(buffer, attempt);
		if (result == GAME_LIST_OK || result == GAME_LIST_ERROR_FORMAT || result == GAME_LIST_ERROR_UNCHECKED)
			break;
		DbgPrint("halo: game list: try %d of %d: %s%s\n", attempt, ATTEMPTS, game_list_error_string(result),
			result == GAME_LIST_ERROR_HTTP ? " (an HTTP error status)" : "");
		for (waited = 0; attempt < ATTEMPTS && waited < RETRY_WAIT && !list_stopping; waited += 500)
			Sleep(500);
	}
	list_error = result;
	if (result == GAME_LIST_OK && !list_stopping)
	{
		fetch_custom_edition_games();
		DbgPrint("halo: game list: %d games (format %d) over %s%s\n", fetched.count, fetched.format,
			list_secure ? "HTTPS" : "plain HTTP", fetched.skipped ? ", some lines left out" : "");
	}
	else if (result == GAME_LIST_ERROR_CONNECT || result == GAME_LIST_ERROR_RESOLVE || result == GAME_LIST_ERROR_TIMEOUT)
	{
		if (!config_boolean("console.bypass_security"))
			DbgPrint("halo: game list: (the internet needs XNet's insecure mode: console.bypass_security = true "
				"in D:\\config.toml)\n");
	}
	shown_secure_next = list_secure;
	set_state(result == GAME_LIST_OK ? _list_done : _list_failed);
	/* (the signed legacy table, when it is due: after the list, so that the
	list is never held up by it; the next fetch's, if this one was stopped) */
	if (!list_stopping)
		xbox_https_table_refresh();
	return 0;
}

XBOX_STACK_THREAD(game_list_thread, "game list", LIST_THREAD_STACK, game_list_thread_body)

void xbox_game_list_request(void)
{
	HANDLE thread;

	/* (the main thread's only; not while a fetch runs, or before its list
	is taken) */
	if (list_state == _list_fetching || !list_taken)
		return;
	/* (network.online off: no list, no Custom Edition games, no signed
	table; the game has read config.toml by the time the screen asks) */
	if (!config_boolean("network.online"))
	{
		static int off_logged;

		if (!off_logged)
			error(ERROR_LOG, "game list: not fetched (network.online is off)");
		off_logged = 1;
		shown_state = XBOX_GAME_LIST_OFF;
		return;
	}
	if (!fetched_list && (fetched_list = malloc(sizeof(*fetched_list))) == NULL)
	{
		shown_error = GAME_LIST_ERROR_CONNECT;
		shown_state = XBOX_GAME_LIST_FAILED;
		error(ERROR_LOG, "game list: no memory for a fetch (%u KB)", (unsigned)(sizeof(*fetched_list) / 1024));
		return;
	}
	memset(fetched_list, 0, sizeof(*fetched_list));
	list_taken = 0;
	__atomic_store_n(&list_stopping, 0, __ATOMIC_SEQ_CST);
	shown_state = XBOX_GAME_LIST_FETCHING;
	set_state(_list_fetching);
	/* (the signed table's cache, and the network rules told of it: once) */
	xbox_https_table_start();
	/* (a stack of its own size: 0 is the main thread's, the XBE's 512 KB, all
	of it committed memory on the Xbox; 48 KB holds the response's buffer
	and the fetch's frames, CONSOLE_HTTPS_STACK_SIZE more the TLS
	session's arena and Mbed TLS's frames, and DELTA_REFRESH_STACK_SIZE the
	signed table's document; all of it given back when the thread ends) */
	thread = CreateThread(NULL, LIST_THREAD_STACK, game_list_thread, NULL, 0, NULL);
	if (thread)
	{
		xbox_memory_heap_allocation("xbox_game_list.c (thread stack)", 0, LIST_THREAD_STACK, thread);
		/* (below the game's thread: a TLS handshake, hundreds of ms of the
		processor's, would hitch the frames) */
		SetThreadPriority(thread, THREAD_PRIORITY_BELOW_NORMAL);
	}
	if (!thread)
	{
		list_error = GAME_LIST_ERROR_CONNECT;
		set_state(_list_failed);
		return;
	}
	CloseHandle(thread);
}

/* (game/xbox_host_status.c's, each frame the console hosts a network game)
a fetch still running stops at its next step: on a 64 MB console its
thread's stack is room the hosted game needs. With no internet the fetch
waits out each try's lookups for most of a minute after boot */
void xbox_game_list_stop(void)
{
	if (list_state != _list_fetching || list_stopping)
		return;
	__atomic_store_n(&list_stopping, 1, __ATOMIC_SEQ_CST);
	error(ERROR_LOG, "game list: the fetch stops (a game is hosted)");
}

void xbox_game_list_update(void)
{
	LONG state = list_state;
	int index;

	/* (and the console's own game on the list: game/xbox_host_status.c) */
	xbox_game_list_host_frame();
	if (list_taken || (state != _list_done && state != _list_failed))
		return;
	list_taken = 1;
	if (state == _list_failed)
	{
		shown_error = list_error;
		shown_state = XBOX_GAME_LIST_FAILED;
		error(ERROR_LOG, "game list: could not get the list from %s (%s)", GAME_LIST_HOST,
			game_list_error_string(list_error));
		free(fetched_list);
		fetched_list = NULL;
		return;
	}
	memcpy(&shown, &fetched, sizeof(shown));
	free(fetched_list);
	fetched_list = NULL;
	shown_error = GAME_LIST_OK;
	shown_state = XBOX_GAME_LIST_READY;
	error(ERROR_LOG, "game list: %d games from %s", shown.count,
		shown_secure_next ? CONSOLE_HTTPS_SITE " (HTTPS)" : GAME_LIST_HOST " (plain HTTP)");
	/* (each game the first time; a refresh's count alone) */
	if (!shown_lists++)
	{
		for (index = 0; index < shown.count; index++)
		{
			const struct game_list_game *game = &shown.games[index];

			char line[256];

			snprintf(line, sizeof(line), "game list: %s | %s | %s | %d/%d | v%u | %s | %s", game->name, game->map,
				game->gametype[0] ? game->gametype : "-", game->players, game->maximum_players, game->version,
				game->region[0] ? game->region : "-", game->state);
			error(ERROR_LOG, "%s", line);
			DbgPrint("halo: %s\n", line);
		}
	}
}

const struct game_list *xbox_game_list_get(int *lists)
{
	if (lists)
		*lists = shown_lists;
	return shown_lists ? &shown : NULL;
}

int xbox_game_list_state(void)
{
	return shown_state;
}

const char *xbox_game_list_error(void)
{
	return game_list_error_string(shown_error);
}

int xbox_game_list_unchecked(void)
{
	return shown_error == GAME_LIST_ERROR_UNCHECKED;
}
