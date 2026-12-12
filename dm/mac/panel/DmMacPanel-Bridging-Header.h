// The C and Objective-C functions the Mac settings panel (dm/mac/panel/, compiled into dmhost by dm/host/Makefile)
// calls. dm/mac/panel/MacPanel.swift imports its rows, this bridging header the whole module.
#import "dm.h"                    // the cheats API (dm_cheat*, hle_cheats.c) for the 金手指 page
#import "cheats_panel_model.h"    // the four categories and row names, shared with the iOS panel and the classic AppKit one
#import "panel_live.h"            // dm_setting_live_mac / dm_setting_save_mac: apply a row live / store its saved choice
#import "hle.h"                   // dm_audio_muted (a row's current value), the rest of hoist
void front_picture_shape(int w, int h);   // front.h; not needed by the panel but the same C surface as the iOS bridge
