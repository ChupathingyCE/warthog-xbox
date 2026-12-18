/*
XBOX_SDK_LAYOUT.C

The SDK structures' layouts as the game's units see them, through the
January SDK's declarations (the game's port/include/xdk): the same numbers
as the libraries' side, src/xbox_sdk_layout.c, but for the structures the
platform layer converts (include/xbox_sdk_layout.h). Only checks: no code or
data.
*/

#include <xtl.h>

#define XBOX_SDK_LAYOUT_GAME
#include "../include/xbox_sdk_layout.h"
