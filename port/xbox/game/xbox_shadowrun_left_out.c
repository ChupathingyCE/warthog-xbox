/*
XBOX_SHADOWRUN_LEFT_OUT.C

The Shadowrun prototype's mode (the game's port/common/modes/shadowrun/game/shadowrun_*.c),
which the console does not build: the shared game code asks it
unconditionally, so it is answered here as the desktop's mode answers with
its pack absent. The mode is never on, no Shadowrun map is opened, and the
game plays as it did before the mode came in. The Xbox's build of the mode
is its own (Shadowthingy).

With it, the two C library calls the mode's game type
(source/game/game_engine_shadowrun.c, built here and never run outside the
mode) makes that the console's C runtime lacks.
*/

#include "cseries.h"

#include <stddef.h>
#include "math/real_math.h"

struct widget_instance;

/* ---------- the mode */

boolean shadowrun_mode_active(void)
{
	return FALSE;
}

boolean shadowrun_mode_build(char const *build, unsigned long size)
{
	(void)build;
	(void)size;
	return FALSE;
}

boolean shadowrun_mode_open_map_2005(void)
{
	return FALSE;
}

boolean shadowrun_mode_map_file(char const *map, char *file, long size)
{
	(void)map;
	(void)file;
	(void)size;
	return FALSE;
}

char const *shadowrun_mode_map_name(char const *map)
{
	(void)map;
	return NULL;
}

void shadowrun_mode_map_cannot_hold(long game_type)
{
	(void)game_type;
}

unsigned long shadowrun_mode_tag_cache_offset(void)
{
	return 0;
}

boolean shadowrun_mode_hud_replaces_stock(void)
{
	return FALSE;
}

short shadowrun_mode_hud_messages_top(short top)
{
	return top;
}

boolean shadowrun_mode_cheat_refused(char const *what)
{
	(void)what;
	return FALSE;
}

void shadowrun_mode_log(char const *format, ...)
{
	(void)format;
}

/* (no map kind of its own: the loader sees Halo's maps only) */
short shadowrun_mode_weapon_slots(void)
{
	/* Halo's two */
	return 2;
}

void shadowrun_mode_register(void)
{
}

/* (the one row, the level the mode's LOAD CAMPAIGN plays without the
2004 build's maps, as shadowrun_mode.c gives it) */
short shadowrun_mode_campaign_rows(void)
{
	return 1;
}

char const *shadowrun_mode_campaign_row_level(long row)
{
	(void)row;
	return "levels\\test\\hangemhigh\\missionlet";
}

void shadowrun_lobby_roster_update(struct widget_instance *screen)
{
	(void)screen;
}

/* ---------- its abilities, buy menu, grapple, layouts and network state */

boolean shadowrun_abilities_biped_jump(long biped_index, real_plane3d const *ground_plane, real_vector3d *up)
{
	(void)biped_index;
	(void)ground_plane;
	(void)up;
	return FALSE;
}

void shadowrun_abilities_biped_physics(long biped_index, boolean airborne, boolean *climbs)
{
	(void)biped_index;
	(void)airborne;
	(void)climbs;
}

void shadowrun_abilities_biped_physics_done(long biped_index, real last_ground_k, boolean airborne, long no_material)
{
	(void)biped_index;
	(void)last_ground_k;
	(void)airborne;
	(void)no_material;
}

long shadowrun_abilities_creature_caster(long object_index)
{
	(void)object_index;
	return NONE;
}

real shadowrun_abilities_difficulty_scale(real value, real lower, real upper)
{
	(void)lower;
	(void)upper;
	return value;
}

boolean shadowrun_abilities_difficulty_command(char const *command, char const *arguments)
{
	(void)command;
	(void)arguments;
	return FALSE;
}

boolean shadowrun_abilities_drop_command(char const *arguments)
{
	(void)arguments;
	return FALSE;
}

boolean shadowrun_abilities_loadout_command(char const *arguments)
{
	(void)arguments;
	return FALSE;
}

boolean shadowrun_abilities_recording_command(char const *arguments)
{
	(void)arguments;
	return FALSE;
}

boolean shadowrun_abilities_spawn_command(char const *arguments)
{
	(void)arguments;
	return FALSE;
}

real shadowrun_abilities_gravity_scale(long biped_index)
{
	(void)biped_index;
	return 1.0f;
}

real shadowrun_abilities_camera_height_scale(long biped_index)
{
	return 1.f;
}

real shadowrun_abilities_weapon_error_scale(long player_index, long weapon_index)
{
	(void)player_index;
	(void)weapon_index;
	return 1.0f;
}

long shadowrun_abilities_tech_level(long player_index, long tech)
{
	(void)player_index;
	(void)tech;
	return 0;
}

boolean shadowrun_abilities_touch_item(long player_index, long item_index)
{
	(void)player_index;
	(void)item_index;
	return FALSE;
}

void shadowrun_abilities_player_control(long player_index, word *control_flags)
{
	(void)player_index;
	(void)control_flags;
}

void shadowrun_abilities_unit_update(long unit_index)
{
	(void)unit_index;
}

void shadowrun_abilities_update(void)
{
}

void shadowrun_abilities_new_round(void)
{
}

void shadowrun_abilities_reset(void)
{
}

void shadowrun_buy_menu_open_for_phase(short local_player_index)
{
	(void)local_player_index;
}

void shadowrun_buy_menu_close(short local_player_index)
{
	(void)local_player_index;
}

boolean shadowrun_buy_menu_takes_start(short local_player_index)
{
	(void)local_player_index;
	return FALSE;
}

void shadowrun_buy_menu_player_input(short local_player_index, real *throttle_forward, real *throttle_left,
	unsigned long *unit_control_flags, boolean accept, boolean back)
{
	(void)local_player_index;
	(void)throttle_forward;
	(void)throttle_left;
	(void)unit_control_flags;
	(void)accept;
	(void)back;
}

void shadowrun_buy_menu_rasterize(short local_player_index)
{
	(void)local_player_index;
}

void shadowrun_buy_menu_reset(void)
{
}

void shadowrun_test_carry_input(short local_player_index, real *throttle_forward, real *throttle_left,
	unsigned long *unit_control_flags)
{
	(void)local_player_index;
	(void)throttle_forward;
	(void)throttle_left;
	(void)unit_control_flags;
}

boolean shadowrun_grapple_biped_physics(long biped_index, boolean airborne, real_vector3d *velocity,
	real_vector3d *movement_desired)
{
	(void)biped_index;
	(void)airborne;
	(void)velocity;
	(void)movement_desired;
	return FALSE;
}

void shadowrun_grapple_unit_update(long unit_index)
{
	(void)unit_index;
}

void shadowrun_grapple_reset(void)
{
}

boolean shadowrun_layouts_ctf_flags(void)
{
	return FALSE;
}

boolean shadowrun_layouts_apply(void)
{
	return FALSE;
}

void shadowrun_network_update(void)
{
}

void shadowrun_network_reset(void)
{
}

/* ---------- the C runtime's missing calls */

/* (no environment on the console) */
char *getenv(char const *name)
{
	(void)name;
	return NULL;
}

/* (and nothing sets a variable: the game clears one it has read) */
int _putenv_s(char const *name, char const *value)
{
	(void)name;
	(void)value;
	return 0;
}

/* (the x87's own rounding, the current mode's: to nearest, ties to even) */
long lrintf(float value)
{
	long result;

	__asm__("fistpl %0" : "=m"(result) : "t"(value) : "st");
	return result;
}
