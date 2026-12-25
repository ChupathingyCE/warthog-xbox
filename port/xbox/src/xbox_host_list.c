/*
XBOX_HOST_LIST.C

The console's own game on the game list (xbox_host_list.h). A desktop
host's browser.c announces its internet game to the site; the console has
no browser.c, so this announces the multiplayer or co-op game it hosts for
the internet the same way: POST /v1/announce (form encoded: the invite's
digits, the game's name, map, game type, players and most players, open,
teams, the network version, the platform key, architecture and build) over
HTTPS to stats.chupathingy.org
(xbox_https.c, the site's key pinned; never plain HTTP, since the form
holds the invite), again every ANNOUNCE_INTERVAL and soon after the game
changes, as the site forgets a game not announced for 75 seconds; and POST
/v1/withdraw when it ends.

Each request runs on a short-lived thread of its own (as a report's does,
xbox_reports.c), whose stack holds the TLS session and is given back when
it ends, below the game's priority. One is started only with
ANNOUNCE_RESERVE free beside its stack, so a 64 MB console in a busy level
keeps its margin: it tries again later, and the site may meanwhile drop the
game until it does. No address is logged.
*/

#include <xtl.h>
#include <stdio.h>
#include <string.h>

#include "port/console/https/console_https.h"
#include "port/linux/include/delta.h"

#include "../include/xbox_host_list.h"
#include "../include/xbox_https.h"
#include "../include/xbox_memory.h"
#include "../include/xbox_stack.h"

int snprintf(char *buffer, size_t size, const char *format, ...);
void platform_log(const char *format, ...);
void xbox_memory_heap_allocation(const char *file, long line, unsigned long size, const void *address);
/* (Delta Peer's: this machine's platform key, and its 8 bytes on the wire) */
void delta_peer_local_key(struct delta_platform_key *key);
void delta_wire_write_key(unsigned char *data, const struct delta_platform_key *key);
extern unsigned char transport_initialized;

#ifndef HALO_VERSION
#define HALO_VERSION "dev"
#endif

/* milliseconds */
#define ANNOUNCE_INTERVAL 45000
/* (a change, players joining or leaving, at most this often) */
#define CHANGE_INTERVAL 5000
#define RETRY_INTERVAL 30000
#define MEMORY_RETRY_INTERVAL 10000
#define REQUEST_TIMEOUT 15000

#define ANNOUNCE_STACK (CONSOLE_HTTPS_STACK_SIZE + 16 * 1024)
/* what must stay free beside the thread (xbox_reports.c's REPORT_RESERVE) */
#define ANNOUNCE_RESERVE (256ul * 1024)

#define FORM_SIZE 1024

/* the request the thread makes, and what came of it: the main thread
fills it while busy is 0, the thread clears busy when it is done */
static struct
{
	char path[16];
	char form[FORM_SIZE];
	int withdrawal;
	int status;
	int sent;
} request;
static volatile LONG busy;

static struct
{
	int state;
	/* the game announced last (its invite empty: none listed) */
	struct xbox_hosted_game announced;
	int announced_once;
	DWORD announce_time;
	/* a request of ours whose answer has not been read yet */
	int waiting;
	/* (said once a game: the memory was short) */
	int memory_logged;
} host;

/* a form POST to the site: the answer's status, and its body in reply */
static int call_form(const char *path, const char *form, int *status, char *reply, int reply_size)
{
	unsigned long received = 0, body_size;
	const char *body;
	int result;

	*status = 0;
	result = console_https_request(CONSOLE_HTTPS_SITE, path, form, "application/x-www-form-urlencoded", reply,
		(unsigned long)reply_size - 1, &received, REQUEST_TIMEOUT);
	if (result != CONSOLE_HTTPS_OK)
	{
		reply[0] = 0;
		return result;
	}
	if (!console_https_parse_response(reply, received, status, &body, &body_size))
	{
		reply[0] = 0;
		return CONSOLE_HTTPS_ERROR_RESPONSE;
	}
	memmove(reply, body, body_size);
	reply[body_size] = 0;
	return CONSOLE_HTTPS_OK;
}

static unsigned long __stdcall announce_thread_body(void *parameter)
{
	char reply[512];
	int result;

	(void)parameter;
	request.status = 0;
	request.sent = 0;
	reply[0] = 0;
	if (transport_initialized)
	{
		xbox_https_start();
		result = call_form(request.path, request.form, &request.status, reply, sizeof(reply));
		request.sent = result == CONSOLE_HTTPS_OK;
		if (!request.sent)
			platform_log("Game list: HTTPS: %s", console_https_error_string(result));
		else if (request.status != 200)
		{
			reply[strcspn(reply, "\r\n")] = 0;
			platform_log("Game list: %s refused (%d %s)", request.path, request.status, reply);
		}
	}
	__atomic_store_n(&busy, 0, __ATOMIC_SEQ_CST);
	return 0;
}

XBOX_STACK_THREAD(announce_thread, "game list host", ANNOUNCE_STACK, announce_thread_body)

static void form_add(char *form, int size, const char *name, const char *value)
{
	static const char digits[] = "0123456789ABCDEF";
	int used = (int)strlen(form);

	if (used + (int)strlen(name) + 3 >= size)
		return;
	used += snprintf(form + used, (size_t)(size - used), "%s%s=", used ? "&" : "", name);
	for (; *value && used + 4 < size; value++)
	{
		unsigned char c = (unsigned char)*value;

		if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-' || c == '_' ||
			c == '.' || c == '~')
		{
			form[used++] = (char)c;
		}
		else
		{
			form[used++] = '%';
			form[used++] = digits[c >> 4];
			form[used++] = digits[c & 15];
		}
	}
	form[used] = 0;
}

static void form_add_number(char *form, int size, const char *name, long value)
{
	char text[16];

	snprintf(text, sizeof(text), "%ld", value);
	form_add(form, size, name, text);
}

static void announcement(const struct xbox_hosted_game *game)
{
	struct delta_platform_key key;
	unsigned char bytes[8];
	char hex[17];
	int index;

	request.form[0] = 0;
	form_add(request.form, FORM_SIZE, "invite", game->invite);
	form_add(request.form, FORM_SIZE, "name", game->name);
	form_add(request.form, FORM_SIZE, "map", game->map);
	form_add_number(request.form, FORM_SIZE, "engine", game->engine);
	if (game->gametype[0])
		form_add(request.form, FORM_SIZE, "gametype", game->gametype);
	form_add_number(request.form, FORM_SIZE, "players", game->players);
	form_add_number(request.form, FORM_SIZE, "maximum_players", game->maximum_players);
	form_add(request.form, FORM_SIZE, "open", game->open ? "1" : "0");
	form_add_number(request.form, FORM_SIZE, "score_limit", 0);
	form_add(request.form, FORM_SIZE, "teams", game->teams ? "1" : "0");
	form_add_number(request.form, FORM_SIZE, "version", (long)game->version);
	/* (what the host says of itself: docs/delta/list.md's host fields) */
	memset(&key, 0, sizeof(key));
	delta_peer_local_key(&key);
	delta_wire_write_key(bytes, &key);
	for (index = 0; index < 8; index++)
		snprintf(hex + 2 * index, 3, "%02x", bytes[index]);
	form_add(request.form, FORM_SIZE, "platform_key", hex);
	form_add(request.form, FORM_SIZE, "arch", "x86");
	form_add(request.form, FORM_SIZE, "build", HALO_VERSION);
	form_add(request.form, FORM_SIZE, "roster", "");
}

static int start_request(const char *path, int withdrawal)
{
	HANDLE thread;

	if (busy || !transport_initialized)
		return 0;
	if (xbox_memory_free() < ANNOUNCE_STACK + ANNOUNCE_RESERVE)
	{
		if (!host.memory_logged)
			platform_log("Game list: the game is not listed for now: %lu KB free, %lu KB needed",
				xbox_memory_free() / 1024, (unsigned long)(ANNOUNCE_STACK + ANNOUNCE_RESERVE) / 1024);
		host.memory_logged = 1;
		return 0;
	}
	snprintf(request.path, sizeof(request.path), "%s", path);
	request.withdrawal = withdrawal;
	__atomic_store_n(&busy, 1, __ATOMIC_SEQ_CST);
	thread = CreateThread(NULL, ANNOUNCE_STACK, announce_thread, NULL, 0, NULL);
	if (!thread)
	{
		__atomic_store_n(&busy, 0, __ATOMIC_SEQ_CST);
		return 0;
	}
	xbox_memory_heap_allocation("xbox_host_list.c (thread stack)", 0, ANNOUNCE_STACK, thread);
	/* (below the game's thread: a TLS handshake, hundreds of ms of the
	processor's, would hitch the frames of the level being played) */
	SetThreadPriority(thread, THREAD_PRIORITY_BELOW_NORMAL);
	CloseHandle(thread);
	host.waiting = 1;
	return 1;
}

static int elapsed(DWORD since, DWORD interval)
{
	return GetTickCount() - since >= interval;
}

/* the answer to our last request, once it came */
static void take_answer(void)
{
	if (!host.waiting || busy)
		return;
	host.waiting = 0;
	if (request.withdrawal)
	{
		platform_log("Game list: the game is no longer listed");
		return;
	}
	if (request.sent && request.status == 200)
	{
		if (host.state != XBOX_HOST_LIST_LISTED)
			platform_log("Game list: the game is listed on " CONSOLE_HTTPS_SITE);
		host.state = XBOX_HOST_LIST_LISTED;
		host.memory_logged = 0;
	}
	else
		host.state = XBOX_HOST_LIST_FAILED;
}

static int same_game(const struct xbox_hosted_game *first, const struct xbox_hosted_game *second)
{
	return !strcmp(first->invite, second->invite) && !strcmp(first->name, second->name) &&
		!strcmp(first->map, second->map) && !strcmp(first->gametype, second->gametype) &&
		first->players == second->players && first->maximum_players == second->maximum_players &&
		first->open == second->open && first->teams == second->teams && first->version == second->version;
}

static void withdraw(void)
{
	request.form[0] = 0;
	form_add(request.form, FORM_SIZE, "invite", host.announced.invite);
	if (start_request("/v1/withdraw", 1))
	{
		host.announced.invite[0] = 0;
		host.announced_once = 0;
	}
}

void xbox_host_list_update(const struct xbox_hosted_game *game)
{
	DWORD wait;

	take_answer();
	if (busy)
		return;
	if (!game || !game->invite[0])
	{
		/* (one listed before taken off; then nothing) */
		if (host.announced_once && host.announced.invite[0])
			withdraw();
		else
		{
			host.state = XBOX_HOST_LIST_NONE;
			host.memory_logged = 0;
		}
		return;
	}
	/* (a new invite: the old one's listing taken off first) */
	if (host.announced_once && strcmp(host.announced.invite, game->invite))
	{
		withdraw();
		return;
	}
	if (!host.announced_once)
		wait = host.state == XBOX_HOST_LIST_FAILED ? RETRY_INTERVAL :
			host.state == XBOX_HOST_LIST_NO_MEMORY ? MEMORY_RETRY_INTERVAL : 0;
	else if (host.state == XBOX_HOST_LIST_FAILED)
		wait = RETRY_INTERVAL;
	else if (!same_game(game, &host.announced))
		wait = CHANGE_INTERVAL;
	else
		wait = ANNOUNCE_INTERVAL;
	if (host.state == XBOX_HOST_LIST_NONE)
		host.state = XBOX_HOST_LIST_LISTING;
	if ((host.announced_once || host.state == XBOX_HOST_LIST_FAILED || host.state == XBOX_HOST_LIST_NO_MEMORY) &&
		!elapsed(host.announce_time, wait))
	{
		return;
	}
	announcement(game);
	host.announce_time = GetTickCount();
	if (!start_request("/v1/announce", 0))
	{
		if (host.memory_logged && host.state != XBOX_HOST_LIST_LISTED)
			host.state = XBOX_HOST_LIST_NO_MEMORY;
		return;
	}
	host.announced = *game;
	host.announced_once = 1;
}

int xbox_host_list_state(void)
{
	return host.state;
}

int xbox_host_list_route(void)
{
	XNADDR address;
	DWORD status;

	if (!transport_initialized)
		return -1;
	status = XNetGetTitleXnAddr(&address);
	if (status == XNET_GET_XNADDR_PENDING || !(status & (XNET_GET_XNADDR_STATIC | XNET_GET_XNADDR_DHCP | XNET_GET_XNADDR_PPPOE)))
		return -1;
	return (status & XNET_GET_XNADDR_GATEWAY) != 0;
}
