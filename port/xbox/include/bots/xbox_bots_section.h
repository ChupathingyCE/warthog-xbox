/*
XBOX_BOTS_SECTION.H

Included first in each of the bots' units (build.py, --xbox-bots), whose
code, constants and data build.py moves to XBE sections of their own (XBOTS,
and XBOTSB for what starts as zero), which the console does not load at boot
(tools/xbox_bots_sections.py). A console carries the bots in its memory only
while it hosts a game with bots (game/xbox_bots.c loads them, and lets them
go when the game is over), so a 64 MB console that joins, or plays without
bots, has every byte it had before.

Their entry points, which the game calls (players.c, main.c, damage.c), are
named again here: the game calls game/xbox_bots.c's, which call these only
while the sections are loaded.
*/

#ifndef __XBOX_BOTS_SECTION_H
#define __XBOX_BOTS_SECTION_H

#define mpbots_initialize_for_new_map xbox_bots_section_initialize_for_new_map
#define mpbots_dispose_from_old_map xbox_bots_section_dispose_from_old_map
#define mpbots_update_actions xbox_bots_section_update_actions
#define mpbots_lobby_update xbox_bots_section_lobby_update
#define mpbots_damage_dealt xbox_bots_section_damage_dealt

#endif
