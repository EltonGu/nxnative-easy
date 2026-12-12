// The live-apply bridge between the SwiftUI settings panel (dm/mac/panel/, Mac) and the running game, plus the
// saved-choice writer. The panel's rows call these through the bridging header:
//   - dm_setting_live_mac(env, value): change a setting the running game reads every frame / on the next present, right
//     now. Returns 1 when the value was applied live, 0 when this setting is only read at launch (the panel then shows
//     "重启生效" and relies on dm_setting_save_mac for the next start).
//   - dm_setting_save_mac(env, value): store the launcher's saved choice (launcher.<env> in the app's preferences
//     domain) so the next launch starts with it, exactly as the Mac window's Play and Window › Mute Sound do. This is
//     the same persistence LauncherModel.choose() does through UserDefaults.standard; here it is exposed to SwiftUI so a
//     change made in the panel survives the restart without depending on the app's UserDefaults domain (which differs
//     between a packed .app and a bare gen/<id>/dmhost).
// Both run on the main thread (the panel's actions) and never block.
#pragma once

// 1 applied live, 0 accepted for the next start only (read at launch). env is a DM_* name, value its text form.
int dm_setting_live_mac(const char *env, const char *value);
// Store the saved choice launcher.<env> = value (value NULL / "" removes it, i.e. back to the game's default). No-op with
// DM_SAVED_CHOICES=0 or when the app's launcher.json does not list env. The live apply is the caller's job (dm_setting_live_mac).
void dm_setting_save_mac(const char *env, const char *value);
