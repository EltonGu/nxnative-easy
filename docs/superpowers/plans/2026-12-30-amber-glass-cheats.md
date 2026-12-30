# Amber Glass Cheats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved warm-orange in-game cheat cards on Mac and iOS and rebuild Violet 4.0.0 for acceptance.

**Architecture:** Share presentation models and SwiftUI cards in the already shared settings source. Keep platform-specific navigation, presentation, actions and state refresh in their existing views. Preserve the host as the source of truth.

**Tech Stack:** SwiftUI, UIKit, AppKit, existing C cheat APIs, Python unittest, Xcode.

**Spec:** [Approved design](../specs/2026-12-30-amber-glass-cheats-design.md)

## Global Constraints
- Warm orange #F06E32, 40% light transmission (60% dark tint, not view opacity), opaque text, solid Reduce Transparency fallback, no per-card live blur.
- Two columns where space permits, one on narrow phones, stable order and unpaired full-width cards. Keep 44 pt iOS touch targets, Mac keyboard access and all existing actions.
- No game-specific branches, runtime, save, compiler or cheat content changes. Preserve existing work, packages and saves. No commits, signing or installation on user devices.

## Review Focus
- Choice-only matches must retain original host indices, including duplicate titles.
- Empty search results differ from an empty catalog; master pause preserves saved choices.
- Long Chinese labels and large text must not obscure controls.
- No category metadata must not hide rows or invent game-specific sections.
- Published rows, not just manifest counts, must be verified after launch.

---

### Task 1: Shared display model and cards

**Files:** Modify `dm/ios/Sources/LauncherRow.swift`; create `dm/tools/tests/test_cheat_card_model.py`.

**Interfaces:** `CheatCardItem` with `id: Int32` (host index), title, section, choice labels, selected value and enabled state. `CheatCardModel.filtered(_:query:enabledOnly:) -> [CheatCardItem]`, `CheatCardModel.columns(width:largeText:) -> Int`. `CheatCardGrid` accepts filtered items and `(Int32) -> Void` toggle and `(Int32, Int32) -> Void` choice callbacks.

- [x] Write Swift fixture assertions driven by Python unittest: `test_filter_identity` checks choice-only search returns original index 7 among duplicate titles; `test_empty_and_sections` checks empty input, no results, missing categories and stable order; `test_width` checks 320 → 1, 560 → 2, large text → 1. Run `python3 -m unittest dm.tools.tests.test_cheat_card_model -v`; confirm missing model failure.
- [x] Implement the pure model and shared cards. Use actual available content width, two 240 pt minimum columns plus 12 pt gap, ordered row pairs, native switches and menus, wrapping text and accessibility labels. Read known sections, otherwise use a neutral list. Keep action indices independent of filtered positions. Rerun the fixture; expect all pass.

### Task 2: Native panel integration

**Files:** Modify `dm/mac/panel/MacSettingsPanelView.swift`, `dm/ios/Sources/SettingsPanel.swift`, `dm/host/tests/test_cheat_choices_ui.py`, `dm/host/tests/test_front_mac_cheats_ui.py`, `dm/ios/tests/test_cheats_menu.py`.

**Interfaces:** Consume Task 1; existing `dm_cheat_toggle`, `dm_cheat_choice_set`, `dm_cheats_master_set`, `dm_cheats_reset_all`, reload and safe-mode APIs stay unchanged.

- [x] Add `test_cards_preserve_actions` and `test_cheat_glass_accessibility` for both integrations. Assert reset confirmation, host reread, saved enabled count while paused, search, solid fallback, and no loss of existing footer actions. Run `python3 -m unittest dm.host.tests.test_cheat_choices_ui dm.host.tests.test_front_mac_cheats_ui dm.ios.tests.test_cheats_menu -v` and verify new checks fail before integration.
- [ ] Connect cards and fixed toolbar/footer in each panel. Retain Mac keyboard focus and iOS 560 pt navigation breakpoint, narrow landscape rail, centered iPad panel. Use one native backdrop; verify the iOS presentation keeps the underlying view visible without changing game lifecycle. Keep non-cheat pages unaffected. Rerun tests and compile both targets. Validate search, odd last row, 25 natures, 24 encounter combinations, pause, persistence, reload and cancel/confirm reset.

### Task 3: Rebuild and acceptance

**Files:** Record results in `dm/games/01008F6008C5E000/README.md` and this plan. Use external work and separate outputs, never overwrite prior packages.

**Interfaces:** Normal candidate build entry and package checker, actual Mac runtime and iOS validation handoff.

- [ ] Run `make -C dm/host/tests GAME=01008F6008C5E000 cheats`, `git diff --check`, and `python3 scripts/regress.py check --games` with five available affected profiles selected using `impact`; document unavailable gameplay evidence separately.
- [ ] Set `DM_GAME=01008F6008C5E000`, use the existing external Violet candidate work directory as `$C`. Run `python3 scripts/build_ipa_from_nsp.py "$C" --platform mac-app --cheat-package-mode candidate --language zh-Hans -o "$C/out/Violet-4.0.0-amber.app"`, then repeat with `--platform ios --romfs separate` and `.ipa` output. Expect 64/64 and packaged reset; verify shaders, icon, 17 groups, 82 options, matching RomFS and strict external audit. Verify DMG and apply the 10 GiB delivery rule.
- [ ] Launch Mac with isolated preferences and saves; verify 17 runnable, 0 broken and inspect actual panel rendering and controls. Inspect iPhone landscape/portrait and iPad layouts with a simulator or native fixture where available; distinguish untested hardware and game effects. Provide unsigned IPA and device checklist. Review final diff and report only observed results.


## Acceptance evidence recorded 2026-12-30

Tasks 1 and 2 passed independent source review. Frozen Mac panel SHA-256 is
`5d8fb45e04f3aa1bbc7d1dce3df058d33fe3284ad4d6848b6a1eadad111d5055` and iOS panel is
`052d7acf2b779dd217337513e71968af013d8075db15b97f70dcf3408e7548c5`.
The host suite passed 265/265, scoped UI/model tests passed 17/17 and the native
Mac fixture passed 20/20. Actual iPhoneOS source-set typechecking passed.
No simulator runtime was available. Device touch, keyboard and game-effect
validation remain open, so the broader Task 2 runtime checkbox remains open.

Both normal-entry candidate builds passed 64/64 source-row coverage. Reset
behavior remains pending gameplay verification. Strict package checks for build
`709BFD6611529864` passed with `txt=0` and `switches=17` on the mounted DMG and
extracted IPA. Both packages include 35,937/35,937 shaders. The 12,604,717,520-byte
DMG passed code-signature and CRC verification. The IPA passed `unzip -qt`.
The DMG exceeds 10 GiB, so delivery uses the split IPA and matching RomFS rather
than requiring a merged IPA.

Only Violet and Final Fantasy X/X-2 were locally available for the quick
regression. `regress.py check --baseline HEAD --quick` passed their 35,937 and
5,752 shader checks with no changed MSL. The default merge-base comparison
reported CHANGED for both against the older shader chain. Neither profile had
a boot route, and these regression results establish no gameplay coverage.
A separately coordinated isolated smoke of the bundled Mac `dmhost` published
17 runnable, 0 broken groups for `709BFD6611529864`, all initially off. It reached
`nnMain` and frame 1,500 at a reported 60 fps, then exited through a controlled
exit with status 0. Individual cheat effects and reset behavior were not tested.
The IPA's `romfs.id` index is `f07a3808a5763746`, size 9,958,381,570 bytes. Its
feature and save-compatibility manifests exactly match verified17. Task 3 remains
open for individual effects and iOS device validation. No commit was made.
