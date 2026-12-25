/*
XBOX_HOST_LIST.H

The console's own game on the game list (src/xbox_host_list.c): while it
hosts a multiplayer or co-op game for the internet, the game is announced to
stats.chupathingy.org over HTTPS (POST /v1/announce, as a desktop host's
browser.c announces its game), so the PCs' Online Games and the consoles'
ONLINE GAMES list it, and withdrawn when it ends. game/xbox_host_status.c
tells it the game each frame and shows the lobby's line from its state.
*/

#ifndef __XBOX_HOST_LIST_H
#define __XBOX_HOST_LIST_H

/* the game as the list takes it (UTF-8 and ASCII, NUL terminated) */
struct xbox_hosted_game
{
	/* the invite's digits, after halo://join/ */
	char invite[80];
	char name[48];
	char map[40];
	char gametype[32];
	int engine;
	int players;
	int maximum_players;
	int open;
	int teams;
	unsigned int version;
};

enum
{
	/* not listed: nothing hosted to list, or not yet asked */
	XBOX_HOST_LIST_NONE,
	/* the first announcement on its way */
	XBOX_HOST_LIST_LISTING,
	XBOX_HOST_LIST_LISTED,
	/* the site refused it, or could not be reached */
	XBOX_HOST_LIST_FAILED,
	/* too little memory free for an HTTPS request now: tried again later */
	XBOX_HOST_LIST_NO_MEMORY,
};

/* the main thread's, each frame: the game to list, or NULL for none (one
listed before is then withdrawn) */
void xbox_host_list_update(const struct xbox_hosted_game *game);
/* XBOX_HOST_LIST_* */
int xbox_host_list_state(void);

/* whether the console has a way out to the internet: 1 (XNet has a
gateway), 0 (none: a network of consoles alone), -1 (not known yet) */
int xbox_host_list_route(void);

#endif
