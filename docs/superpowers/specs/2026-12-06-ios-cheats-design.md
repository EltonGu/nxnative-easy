# iOS Cheats UI — design

Date: 2026-12-06
Branch base: feat/mac-menu-zh

## Intent and why

The Atmosphère cheat engine (`dm/host/hle_cheats.c`) is already compiled into the
iOS target and runs (`dm_cheats_init()` in `dm/host/main.c:148`,
`dm_cheats_present()` in `dm/host/hle_os.c:81`). The Mac front end already has a
full UI (`dm/host/front_mac.m`: Cheats menu + floating `DmCheatsPanel`). iOS has
**no front-end UI at all** and, critically, **never points the engine at a cheat
folder**: iOS `main.m` does not set `DM_ROOT`, and the engine's `g_dir` is
`DM_CHEATS` or `<DM_ROOT>/cheats` (`hle_cheats.c:129`, `:50`) — so on iOS today
`g_dir` is empty and zero cheats load even if files exist.

Goal: give iPhone/iPad a working in-game cheats UI, reusing the existing iOS
interaction language, and make cheat files reach the device (packed with the
game at build time, per the owner's earlier decision).

## Decisions taken with the owner (this conversation)

- **UI form**: a `UIMenu` submenu hung off the existing gear menu (option A). Not
  a standalone panel/sheet (option B was declined).
- **Entry / close**: open = tap the top-centre gear menu → "金手指 (Cheats)";
  close = tap outside the menu or pick another item (system `UIMenu` behaviour,
  no custom close logic).
- **Toggles**: `UIAction` rows with check state (`state = .on/.off`), tap toggles
  via `dm_cheat_toggle(i)`; the menu title states "点按开关" so the check reads as
  a switch. Not a real `UISwitch` (that would need the declined standalone
  panel). Master switch its own row; unsupported (`kind==2`) rows greyed with
  `dm_cheat_why_at(i)`; section/label rows (`kind==3`) as inline section headers.
- **File source**: packed into the app at build time, copied to the sandbox on
  first start (owner: "构建时随游戏源包提供").
- **Platform limit is surfaced, never faked**: iPhone/iPad code pages are
  signature-protected and unwritable, so only data-type cheats run; ASM/write-code
  cheats are refused by the engine (`kind==2`). The UI must show these disabled
  with their reason — see `docs/reference/cheats.md` difference table, last row.

## Approaches considered

1. **Gear-menu submenu (`UIMenu`)** — chosen. Zero new entry button, reuses
   `GameMenu.swift`'s rebuild-on-open model and the existing `.on/.off` state
   idiom used for pad layouts. Smallest closed loop.
2. **Standalone sheet/panel with real `UISwitch` rows** — declined by owner.
   Closest to the Mac panel but far more work and awkward over a running game
   (system sheet over the pad/touch layer).
3. **Files-only, no UI** — rejected: engine still needs `DM_CHEATS` set, and no
   UI is unusable for players.

## What must change (parts of the how)

### 1. Packaging (build side)
- `scripts/build_ipa_from_nsp.py` / `dm/ios/tools/stage_resources.sh`: if the
  game's cheat source exists (a `cheats/` folder of
  `atmosphère/contents/<titleID>/cheats/<buildID>.txt`-shaped files in the NSP
  folder), copy it into the `.app` resource bundle under `cheats/`. No source →
  no change (behaviour identical).
- `stage_resources.sh` is already the "copy the active game's resources into the
  app before CodeSign" hook (`dm/ios/tools/stage_resources.sh:2`), so this slots
  in there.

### 2. Loading (iOS `main.m` start-up, `dm/ios/Sources/main.m` env block ~:227-235)
- First start: copy bundled `.app/cheats/*` into `Documents/cheats/` (writable
  sandbox, so `<build>.enabled` / `<build>.values` state persists and the folder
  is visible in the Files app for hand edits).
- `setenv("DM_CHEATS", <Documents>/cheats, 1)`. This is the piece that makes the
  engine find the files at all on iOS.
- **Ordering**: the copy and the setenv must both happen in `startGame`'s env
  block, i.e. after the game's modules are chosen but **before** the host calls
  `dm_cheats_init()` (`dm/host/main.c:148`, which reads `DM_CHEATS` / `DM_ROOT`).
  The existing env block runs at that point, so slotting in there is correct.
- Existing `dm_cheats_init()` (main.c:148) then loads by build ID; no engine
  change needed.

### 2b. Packaging path (corrected per builder review)
The repo has **no committed `cheats/` folder or `*.cheats.toml`** and
`build_ipa_from_nsp.py` has **no cheat reference**. The engine's real default
folder is `<DM_ROOT>/cheats` where `DM_ROOT` = the game's work folder
`<NSP folder>/<titleID>-work/` (Mac, `dm/mac/launcher.c:219`). `cheat_anchor.py
compile … -o <folder>` writes `<buildID>.txt` into whatever `-o` the player names,
conventionally `<titleID>-work/cheats/`. So the packaging source is **not**
`<NSP folder>/<titleID>/cheats/`. To feed packaging a new resource slot
`DM_RESOURCE_CHEATS` is threaded through `dm/ios/tools/gen_resources.py` (beside
`DM_RESOURCE_ROMFS`/`_PSO`/`_AOC`) into `Gen/resources.env`, and
`stage_resources.sh` copies it into `<App>/cheats` when the source dir exists and
holds a `<buildID>.txt` matching `dm_main_build()`; otherwise no-op.

### 3. UI (iOS front end)
- **Bridging header (blocker)**: `dm/ios/Sources/DmIOS-Bridging-Header.h` currently
  imports only `DmGameMenu.h`, `DmRotation.h`, `front.h`. It must add
  `#import "dm.h"` (or a dedicated cheats header) — none of the `dm_cheat*`
  symbols are visible to Swift until it does.
- `dm/ios/Sources/GameMenu.swift` + `dm/ios/Sources/DmGameMenu.h`: in
  `gameMenuItems()` (`GameMenu.swift:40-68`), append a `UIMenu(title: "金手指", …)`
  built only when `dm_cheats_found()` is true. Rows from `dm_cheats_ncheats()`,
  using `dm_cheat_section_at`/`dm_cheat_flags_at` for the label/section rows:
  - plain: `UIAction`, `state = dm_cheat_on_at(i) ? .on : .off`, tap →
    `dm_cheat_toggle(i)`;
  - master (`kind==1`): its own row, shown on, not tappable;
  - disabled (`kind==2`): greyed, title carries `dm_cheat_why_at(i)`;
  - label/section (`kind==3`): inline section header (`dm_cheat_section_at`, `dm_cheat_flags_at`);
  - top: master on/off row (`dm_cheats_master()` / `dm_cheats_master_set`);
  - a "重载" row → `dm_cheats_reload()`.
- Text via the existing `DM_GAME_MENU_TEXT` localisation channel; add
  `GameMenuText` cases **at the end** (after `screenshot`) so existing positions
  stay stable for older front ends (`GameMenu.swift:9-10`, enum starts line 10).

### 4. Numeric ("ask") cheats — first version
Owner proposed and I agree: first version shows the current value only
(`dm_cheat_value_get`) and tells the user to edit `<build>.values` in Files;
an in-app input via `UIAlertController` is a later version. Numbers need a
keyboard + bounds check (`dm_cheat_value_bounds`) — deferred to keep the first
version shippable.

### 5. Sections — first version
Flat list in file order, section/label rows as inline headers (UIMenu nesting
too deep to tap comfortably).

## Non-goals
- Android.
- Standalone floating panel / real `UISwitch` rows.
- In-app numeric input (v2), cheat search/download (owner ruled out).
- Any engine (`hle_cheats.c`) change.

## Constraints / facts to preserve
- iOS `main.m` sets no `DM_ROOT` (`dm/mac/launcher.c:219` does, Mac only).
- Cheat file name keys on the main NSO build ID, first 16 hex digits
  (`dm_main_build()`, `hle_cheats.c:2-3`), upper case.
- `dm_game_menu()` returns a retained `UIMenu`, rebuilt on every open
  (`DmGameMenu.h`; `DmGamepad.m:231` `_menu.menu = CFBridgingRelease(dm_game_menu())`).
- Menu text size fixed in `front_ios.m:185`.

## Resolved decisions
- **Reload row**: included in v1 (`dm_cheats_reload()`).
- **Cheat source path**: taken automatically from
  `<NSP folder>/<titleID>-work/cheats/` (the engine's real default folder),
  fed through a new `DM_RESOURCE_CHEATS` slot. No extra flag to the player.
