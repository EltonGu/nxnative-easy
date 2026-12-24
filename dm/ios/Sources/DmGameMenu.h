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
void front_ios_quit(void);   // front_ios.m: clean in-game quit (delivers ExitRequest while the game holds the exit lock, flushes cloud saves, then shuts down)
bool dm_pad_custom_offered(void);   // touch controls are active (not in Tap, no controller connected, not hidden by keyboard use)
bool dm_pad_swap_face(void);   // A/B and X/Y swapped on the touch diamond
void dm_pad_swap_face_set(bool on);
bool dm_pad_control_shown(int control);   // 0 = left stick, 1 = D-pad, 2 = right stick, 3 = L3 / R3
void dm_pad_control_set(int control, bool on);
int dm_pad_scale(void);   // 80, 100 or 120 (percent)
void dm_pad_scale_set(int pct);
int dm_pad_opacity(void);   // 25, 50, 75 or 100 (percent)
void dm_pad_opacity_set(int pct);
bool dm_pad_custom_changed(void);   // any touch customization differs from default
void dm_pad_custom_reset(void);   // restores all touch customizations to defaults
void dm_gamepad_touch_feedback(bool on);   // DM_TOUCH_HAPTICS
void dm_gamepad_open_editor(void);   // DmGamepad.m: open the touch-control editor from the settings panel (SettingsPanel.swift 操控 → 编辑控制)
void dm_gamepad_present_settings(void);   // DmGamepad.m: present the settings panel (SettingsPanel.swift) over the game
void dm_gamepad_settings_panel_will_open(void);   // DmGamepad.m: keep the gear visible for the panel's lifetime
void dm_gamepad_settings_panel_did_close(void);   // SettingsPanel.swift: restore the gear button's idle fade after 完成
bool dm_setting_live(const char *env, const char *value);   // front_ios.m: value NULL asks whether the running game takes env at once; otherwise applies it
#ifdef __cplusplus
}
#endif
