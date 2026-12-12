// The in-game menu: GameMenu.swift builds it, and the gamepad's menu button at the top centre opens it (DmGamepad.m). It holds the controller layout, the launcher
// settings the running game takes at once (front_ios.m dm_setting_live), and (when the game has cheats) a 金手指 submenu that toggles them via dm.h's
// dm_cheat* API; the other settings stay on the settings screen before the game starts.
#pragma once
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif
void *dm_game_menu(void);   // GameMenu.swift: a retained UIMenu, rebuilt each time it opens
void front_screenshot_take(void);   // front_ios.m: clean async screenshot of the next presented frame → Photos (fallback: DM_ALBUM_DIR / Documents/album)
int dm_pad_layout(void);   // DmGamepad.m: 0 = 2D, 1 = 3D, 2 = Tap (DM_GAME_PAD_LAYOUT's numbers)
bool dm_pad_layout_offered(int layout);   // Tap only in handheld mode
void dm_pad_layout_set(int layout);   // releases every touch first, and is saved for the next start
void dm_gamepad_touch_feedback(bool on);   // DM_TOUCH_HAPTICS
void dm_gamepad_open_editor(void);   // DmGamepad.m: open the touch-control editor from the settings panel (SettingsPanel.swift 操控 → 编辑控制)
void dm_gamepad_present_settings(void);   // DmGamepad.m: present the settings panel (SettingsPanel.swift) over the game (the gear menu's 游戏设置 row)
bool dm_setting_live(const char *env, const char *value);   // front_ios.m: value NULL asks whether the running game takes env at once; otherwise applies it
#ifdef __cplusplus
}
#endif
