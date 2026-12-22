/*
XBOX_PORT.C

What the shared sources ask of the native builds' platform layer
(port/linux/src) that the console answers itself, until it has more of that
layer: the log, and none of the mouse or the high-res HUD and text. The
screen is port/xbox/src/xbox_screen.c, internet play's platform
port/xbox/src/xbox_p2p.c, the settings port/xbox/src/xbox_config.c.
*/

#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include "../include/xbox_stack.h"
#include <string.h>

#include "port/linux/include/halo_ui_pointer.h"
#include "../include/xbox_log_tag.h"
#include "../p2p/pthread.h"
#include "port/linux/src/port_config.h"

unsigned long __cdecl DbgPrint(const char *format, ...);
/* the game's (cseries/errors.c) */
void error(short priority, const char *format, ...);

/* ---------- the C runtime's newer functions */

/* (xbox_printf.c's: C99's, which the console's C runtime lacks) */
int vsnprintf(char *buffer, size_t size, const char *format, va_list arguments);
int snprintf(char *buffer, size_t size, const char *format, ...);

/* round to the nearest integer, halves to even: adding and taking away 2^52
leaves the integer part, rounded as the FPU rounds (to nearest) */
double rint(double x)
{
	const double two52 = 4503599627370496.0;
	volatile double sum;

	if (x >= two52 || x <= -two52 || x != x)
		return x;
	if (x >= 0.0)
	{
		sum = x + two52;
		return sum - two52;
	}
	sum = x - two52;
	return sum + two52;
}

float rintf(float x)
{
	return (float)rint(x);
}

double sqrt(double x);

float sqrtf(float x)
{
	return (float)sqrt(x);
}

double sin(double x);
double cos(double x);

float sinf(float x)
{
	return (float)sin(x);
}

float cosf(float x)
{
	return (float)cos(x);
}

/* the next float after x toward y */
float nextafterf(float x, float y)
{
	union
	{
		float value;
		unsigned long bits;
	} number;

	if (x != x || y != y)
		return x + y;
	if (x == y)
		return y;
	if (x == 0.0f)
	{
		number.bits = 1;
		return y > 0.0f ? number.value : -number.value;
	}
	number.value = x;
	if ((x < y) == (x > 0.0f))
		number.bits++;
	else
		number.bits--;
	return number.value;
}

/* ---------- the log: the debug monitor at once, and debug.txt from the
main thread (error() is the game's, not for other threads: internet play's
thread's lines wait for the main loop, xbox_log_flush) */

__declspec(dllimport) unsigned long __stdcall GetCurrentThreadId(void);

enum
{
	LOG_QUEUE_LINES = 32,
	LOG_LINE_SIZE = 256,
};

static pthread_mutex_t log_lock = PTHREAD_MUTEX_INITIALIZER;
static char log_queue[LOG_QUEUE_LINES][LOG_LINE_SIZE];
static long log_queue_count;
static long log_queue_dropped;
static unsigned long log_main_thread;

void platform_log(const char *format, ...)
{
	char text[1024];
	va_list arguments;

	va_start(arguments, format);
	vsnprintf(text, sizeof(text), format, arguments);
	va_end(arguments);
	DbgPrint("halo: %s\n", text);
	if (log_main_thread && GetCurrentThreadId() == log_main_thread)
	{
		error(3, "%s", text);
		return;
	}
	pthread_mutex_lock(&log_lock);
	if (log_queue_count < LOG_QUEUE_LINES)
	{
		strncpy(log_queue[log_queue_count], text, LOG_LINE_SIZE - 1);
		log_queue[log_queue_count][LOG_LINE_SIZE - 1] = 0;
		log_queue_count++;
	}
	else
		log_queue_dropped++;
	pthread_mutex_unlock(&log_lock);
}

/* the main loop's (main.c): the other threads' lines into debug.txt */
void xbox_log_flush(void)
{
	char lines[LOG_QUEUE_LINES][LOG_LINE_SIZE];
	long count, dropped, index;

	log_main_thread = GetCurrentThreadId();
	/* (the count read under the lock, every pass: an uncontended lock on
	the console is a few instructions, and the read outside it was a data
	race by C's rules, warthog-xbox #7) */
	pthread_mutex_lock(&log_lock);
	count = log_queue_count;
	if (!count)
	{
		pthread_mutex_unlock(&log_lock);
		return;
	}
	dropped = log_queue_dropped;
	memcpy(lines, log_queue, (size_t)count * LOG_LINE_SIZE);
	log_queue_count = 0;
	log_queue_dropped = 0;
	pthread_mutex_unlock(&log_lock);
	for (index = 0; index < count; index++)
		error(3, "%s", lines[index]);
	if (dropped)
		error(3, "(%ld more lines not logged)", dropped);
}

/* (the game's error dialog: interface/ui_widget.c) */
void display_error_text_deferred(const wchar_t *text, short local_player_index);
void display_error_text_when_main_menu_loaded(const wchar_t *text);
unsigned char main_menu_is_active(void);

/* what the error dialog holds: four lines of about 22 letters in its larger font, above its
"Press START to Continue" */
#define MESSAGE_DIALOG_LETTERS 84

/* a message for the player (a map the game will not load, a game that could
not be joined), from the game's thread: the console has no message box, so
it is the menus' own error dialog, now at the main menu, or when the main
menu is next up. The dialog is small, so it gets the message's first
paragraph, which is the reason (what follows a blank line is advice, a
desktop message box's), cut at a word if that is still too long; the whole
message, with its title, is debug.txt's */
void platform_show_message(const char *title, const char *message)
{
	static wchar_t text[MESSAGE_DIALOG_LETTERS + 4];
	const char *from;
	int length = 0, ended = 0;

	DbgPrint("halo: %s: %s\n", title, message);
	platform_log("%s: %s", title, message);
	for (from = message; *from && length < MESSAGE_DIALOG_LETTERS; from++)
	{
		if (*from == '\n' || *from == '\r')
		{
			/* (a blank line: the paragraph's end) */
			if (from[1] == '\n' || (from[0] == '\r' && from[1] == '\n' && (from[2] == '\r' || from[2] == '\n')))
			{
				ended = 1;
				break;
			}
			if (length && text[length - 1] != L' ')
				text[length++] = L' ';
		}
		else
			text[length++] = (wchar_t)(unsigned char)*from;
	}
	if (!ended && *from)
	{
		/* (cut at the last word that fits whole) */
		while (length > MESSAGE_DIALOG_LETTERS / 2 && text[length - 1] != L' ')
			length--;
		while (length && text[length - 1] == L' ')
			length--;
		text[length++] = L'.';
		text[length++] = L'.';
		text[length++] = L'.';
	}
	while (length && text[length - 1] == L' ')
		length--;
	text[length] = 0;
	if (!length)
		return;
	if (main_menu_is_active())
		display_error_text_deferred(text, -1);
	else
		display_error_text_when_main_menu_loaded(text);
}

/* ---------- the trace switch: console.trace in D:\config.toml
(xbox_config.h) turns on the bring-up traces, the main loop's progress
each second and every hop of internet play's join ("tunnel:" lines), which
also name hosts by their Ethernet addresses. Off, the log has what a
player's report needs: stalls, failures, the game's own events */

int xbox_trace_enabled(void)
{
	static int known = -1;

	if (known < 0)
		known = config_boolean("console.trace");
	return known;
}

/* ---------- the bring-up watchdog: the main loop's progress (main.c's
MAIN_STAGE), to the debug output once a second, and where it is when a
pass takes more than three seconds.

A map's load is one pass too: the copy of a map into its cache file the
first time it is played (game.c's game_precache_new_map and game_unload)
draws the loading screen from inside the pass, so the stage it shows is the
last frame's Present. b30's first copy on a 1.0 console took 20 s of that
(test-20261126), which read as a 17 s freeze at Present. While the game
says a map is loading, the watchdog says nothing until it is done, then one
line with how long the load held the loop; a load still going at 30 s is
said then and each half minute after */

typedef void *HANDLE_TYPE;
__declspec(dllimport) HANDLE_TYPE __stdcall CreateThread(void *attributes, unsigned long stack_size,
	unsigned long (__stdcall *start)(void *), void *parameter, unsigned long flags, unsigned long *id);
__declspec(dllimport) void __stdcall Sleep(unsigned long milliseconds);

volatile unsigned long xbox_main_loops;
const char *volatile xbox_main_stage = "start";

/* (game.c's: a map's load under the loading screen. The game's globals are
there once the main loop has run, before the watchdog starts) */
unsigned char game_map_loading_in_progress(float *progress);

static unsigned long __stdcall xbox_watchdog_body(void *parameter)
{
	/* (the seconds the loop has been held: by a map's load, and by
	anything else) */
	unsigned long last_loops = 0, loading = 0, still = 0;

	(void)parameter;
	for (;;)
	{
		unsigned long loops = xbox_main_loops;

		Sleep(1000);
		if (xbox_main_loops == loops)
		{
			if (game_map_loading_in_progress(NULL))
			{
				/* (a load, the loading screen drawn: not a stall. One that
				goes on is said in debug.txt at 30 s and each half minute
				after, in case it never ends) */
				if (++loading % 30 == 0)
					platform_log("main loop held %lus by a map's load so far (loop %lu)", loading, loops);
				else if (loading % 3 == 0)
					DbgPrint("halo: main loop held %lus by a map's load (loop %lu)\n", loading, loops);
			}
			/* (into debug.txt too, at 3 s and each half minute: the lines
			wait in the queue until the loop runs again) */
			else if (++still == 3 || still % 30 == 0)
				platform_log("main loop stalled %lus at '%s' (loop %lu)", still, xbox_main_stage, loops);
			else if (still % 3 == 0)
				DbgPrint("halo: main loop stalled %lus at '%s' (loop %lu)\n", still, xbox_main_stage, loops);
		}
		else
		{
			if (loading >= 3)
				platform_log("main loop held %lus by a map's load (the loading screen up)", loading);
			if (still >= 3)
				platform_log("main loop ran again after %lus", still);
			loading = 0;
			still = 0;
			if (xbox_trace_enabled())
				DbgPrint("halo: main loop %lu (%lu a second), at '%s'\n", xbox_main_loops, xbox_main_loops - last_loops,
					xbox_main_stage);
		}
		last_loops = xbox_main_loops;
	}
	return 0;
}

XBOX_STACK_THREAD(xbox_watchdog, "watchdog", 16 * 1024, xbox_watchdog_body)

void xbox_watchdog_start(void)
{
	/* (a stack of its own size: 0 is the main thread's, the XBE's 512 KB, all
	of it committed memory on the Xbox. 16 KB, as the retail game's own
	threads: the deepest it goes is platform_log, a 1 KB line and the C
	runtime's formatting, under 4 KB) */
	CreateThread(NULL, 16 * 1024, xbox_watchdog, NULL, 0, NULL);
}

/* (the screen, and the frames between the ticks at display.frame_rate 60:
src/xbox_screen.c) */

/* ---------- input: the controller only */

int halo_ui_pointer_update(int menus_active, struct halo_ui_pointer *pointer)
{
	(void)menus_active;
	(void)pointer;
	return 0;
}

int halo_linux_mouse_aiming(short gamepad_index)
{
	(void)gamepad_index;
	return 0;
}

int halo_linux_mouse_look(short gamepad_index, float *yaw, float *pitch)
{
	(void)gamepad_index;
	(void)yaw;
	(void)pitch;
	return 0;
}

/* ---------- internet play: the desktop builds' p2p.c joins (port/xbox/src/
xbox_p2p.c); what it leaves to p2p_lobby.c and p2p_discord.c, which the
console does without */

void p2p_hardware_id_sanitize(char *destination, int size, const char *source);

void p2p_discord_sanitize(char *destination, int size, const char *source, int name)
{
	(void)name;
	p2p_hardware_id_sanitize(destination, size, source);
}




void p2p_set_hosting_public(int public)
{
	(void)public;
}

void p2p_set_game_listing(const char *name, const char *map, const char *gametype, int engine_type, int open,
	int in_progress, int has_teams)
{
	(void)name;
	(void)map;
	(void)gametype;
	(void)engine_type;
	(void)open;
	(void)in_progress;
	(void)has_teams;
}

const char *log_address(const unsigned char *bytes, int length, int port, char *text, int size);

/* (log_address.h's, as port/linux/src/log_address.c has it: a sockaddr_in's
address and port, as they are in memory) */
const char *log_address_ipv4(unsigned long network_address, unsigned short network_port, char *text, int size)
{
	unsigned int value = (unsigned int)network_address;
	unsigned char bytes[4];
	unsigned char port[2];

	memcpy(bytes, &value, 4);
	memcpy(port, &network_port, 2);
	return log_address(bytes, 4, network_port ? (port[0] << 8 | port[1]) : -1, text, size);
}

/* (log_address.h's, for an internet play peer's address: p2p.c's connected
line. The console's log_address already writes a LAN's as a tag and only
its own and loopback whole, which is what the desktop builds' does here) */
const char *log_address_ipv4_peer(unsigned long network_address, unsigned short network_port, char *text, int size)
{
	return log_address_ipv4(network_address, network_port, text, size);
}

/* ---------- the menus: the Xbox's own (ui.map); the PC version's menus
(port/linux/game/menu_tags.c) are the desktop builds' */

typedef unsigned char boolean_type;
struct widget_instance;
struct event_record;

void menu_tags_loaded(char const *map_name)
{
	(void)map_name;
}

void menu_tags_unloaded(void)
{
}

char const *pc_menus_root_name(void)
{
	return "ui\\shell\\main_menu\\main_menu";
}

char const *pc_menus_screen(char const *name)
{
	return name;
}

boolean_type pc_menu_tag(long tag_index)
{
	(void)tag_index;
	return 0;
}

/* the Chupathingy menus are never up: the Xbox's own are */
boolean_type pc_menus_chupathingy(void)
{
	return 0;
}

/* the loading screen's skip (port/linux/game/loading_screen.c): the
console's loading screen runs to its end, as before */
boolean_type loading_screen_skip_pressed(void)
{
	return 0;
}

boolean_type pc_menu_text_color(struct widget_instance const *widget, void *rgb)
{
	(void)widget;
	(void)rgb;
	return 0;
}

boolean_type pc_menu_event_function_invoke(struct widget_instance *widget, struct event_record *event,
	long function_index, boolean_type *widget_deleted)
{
	(void)widget;
	(void)event;
	(void)function_index;
	(void)widget_deleted;
	return 0;
}

void pc_menu_game_data_function_invoke(struct widget_instance *widget, long function)
{
	(void)widget;
	(void)function;
}

/* the settings' long text, scrolled on focus (ui_widget.c): NONE, the text
drawn as it is */
long pc_menu_text_marquee(struct widget_instance const *widget, boolean_type focus)
{
	(void)widget;
	(void)focus;
	return -1;
}

struct bitmap_data;

boolean_type pc_menu_frame_placement(struct bitmap_data const *bitmap, short *x, short *y, short *width,
	short *height)
{
	(void)bitmap;
	(void)x;
	(void)y;
	(void)width;
	(void)height;
	return 0;
}

/* ---------- the desktop renderer's options (d3d8_gl.c): the Xbox's own
renderer has none of them; shadows at the Xbox's 128 texels */

long halo_shadow_map_scale(void)
{
	return 1;
}

void halo_vertex_shader_lighting(unsigned long handle)
{
	(void)handle;
}

void halo_screen_anti_alias(short x0, short y0, short x1, short y1)
{
	(void)x0;
	(void)y0;
	(void)x1;
	(void)y1;
}

/* ---------- the keyboard and the desktop's settings: none on the console */

/* (halo_keyboard_actions: port/xbox/game/xbox_chat_keys.c) */

void platform_text_typing(int typing)
{
	(void)typing;
}

void platform_scoreboard_scroll(int open, long *notches, long *pages)
{
	(void)open;
	if (notches)
		*notches = 0;
	if (pages)
		*pages = 0;
}

float halo_screen_scale(void)
{
	return 1.0f;
}

/* ---------- addresses in the log (port/linux/src/log_address.h): every
address as a tag salted per run, a LAN's (the private ranges) as lan#, any
other as addr#, so a log still says which machines are on the same
network without saying where (warthog-xbox #20); this console's own (0.x)
and loopback whole. Other machines' Ethernet addresses only as tags, with
the same salt */

__declspec(dllimport) unsigned long __stdcall GetTickCount(void);

static unsigned long log_salt(void)
{
	static unsigned long salt;

	if (!salt)
		salt = GetTickCount() * 2654435761UL | 1;
	return salt;
}

static int log_address_private(const unsigned char *bytes, int length)
{
	if (length != 4)
		return length == 16 && (bytes[0] & 0xFE) == 0xFC;
	return bytes[0] == 10 || bytes[0] == 127 || bytes[0] == 0 ||
		(bytes[0] == 172 && (bytes[1] & 0xF0) == 16) || (bytes[0] == 192 && bytes[1] == 168) ||
		(bytes[0] == 169 && bytes[1] == 254) || (bytes[0] == 100 && (bytes[1] & 0xC0) == 64);
}

const char *log_address(const unsigned char *bytes, int length, int port, char *text, int size)
{
	char host[48];
	char port_text[8] = "";

	if (size <= 0)
		return text;
	if (port >= 0)
		snprintf(port_text, sizeof(port_text), ":%d", port & 0xFFFF);
	if (length == 4 && (bytes[0] == 0 || bytes[0] == 127))
		snprintf(host, sizeof(host), "%u.%u.%u.%u", bytes[0], bytes[1], bytes[2], bytes[3]);
	else
		xbox_log_tag(log_address_private(bytes, length) ? "lan" : "addr", bytes, length, log_salt(), host,
			sizeof(host));
	snprintf(text, (size_t)size, "%s%s", host, port_text);
	return text;
}

/* a host name (network.public_address's, or one typed to join by), as the
desktop builds' log_address_name writes it: "localhost" as it is, any other
only as a tag with the same salt */
const char *log_address_name(const char *name, char *text, int size)
{
	if (!text || size <= 0)
		return "";
	if (!name || !*name)
	{
		snprintf(text, (size_t)size, "unknown");
		return text;
	}
	if (!strcmp(name, "localhost"))
	{
		snprintf(text, (size_t)size, "%s", name);
		return text;
	}
	return xbox_log_tag("name", (const unsigned char *)name, (int)strlen(name), log_salt(), text, size);
}

/* another machine's Ethernet address (6 bytes: an XNADDR's abEnet, or a
tunnel peer's identifier), only ever as a tag */
const char *log_ethernet(const unsigned char *bytes, char *text, int size)
{
	return xbox_log_tag("enet", bytes, 6, log_salt(), text, size);
}
