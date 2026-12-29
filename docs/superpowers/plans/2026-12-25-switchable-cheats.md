# Switchable Cheats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver reusable build-time switches and an FFX HP/money pilot.

**Architecture:** Compile alternate behavior into the selected module, with zero-initialized data selectors. Expose only successfully built features via the existing cheat API, independent of TXT presence.

**Tech Stack:** Python, ARM64 rewriter, C, Swift.

**Spec:** [Design](../specs/2026-12-25-switchable-cheats-design.md)

## Global Constraints

- Easy 1.38.4 (71), f8b89cbb2. Only the sibling worktree. No commits, merges or releases. No edits to existing game builds or shared tool installations.
- Private game scratch under the NSP folder in 0100FE500D0CA000-work/switchable; no signing or installation. Check free space and concurrent builds before heavy work.
- No runtime executable writes. No guessed offsets. English technical docs and code.

## Review Focus

- A different module with the same offset must not match.
- One conflicting site must invalidate the entire feature.
- A missing TXT must still expose built switches.
- Reload or master off must not leave a stale active selector.
- Changing from FFX to X-2 must not carry active effects across.

### Task 1: Verify module identity and trusted profile

- [ ] Inspect original FFX module mapping and original words in isolated inputs. Record evidence in the game note. Stop game-specific emission if the module is unknown; continue framework tests.
- [ ] Add `dm/tools/tests/test_cheat_switch.py` cases `test_wrong_module` and `test_conflicting_site`: assert no emitted sites or rows on mismatch. Run `python3 -B dm/tools/tests/test_cheat_switch.py` and confirm red.
- [ ] Implement `plan_switches(profile, main_bid, module_bid, image, occupied)` in `dm/tools/cheat_switch.py`, returning validated feature groups. Re-run to green.

### Task 2: Build and execute both paths

- [ ] Add `test_disabled_matches_original` and `test_toggle_roundtrip` in the same suite. Compare original vs off results, then on and off again on a synthetic ARM64 fixture. Confirm red.
- [ ] Integrate validated groups into `dm/tools/patch_nso.py` and cache inputs in `scripts/build_ipa_from_nsp.py`. Reject unsupported relocation and overlapping rewrites. Package only emitted descriptors with module identity. Verify tests green and no-profile output unchanged.

### Task 3: Runtime and list integration

- [ ] In `dm/host/tests/t_cheats.c` test `dm_cheats_found()` without TXT, mixed rows, separate switches, master off, reload and module mismatch. Confirm failures with the host cheat test target.
- [ ] Extend `dm/host/hle_cheats.c` and `dm/host/dm.h` to expose built rows and publish effective state atomically. Use existing menu APIs in `dm/ios/Sources/SettingsPanel.swift` and `dm/ios/Sources/GameMenu.swift`. Re-run host tests and verify no regression for ordinary cheats.

### Task 4: FFX pilot and verification

- [ ] Test verified profile against wrong builds and X-2 before registering HP and money in the 0100FE500D0CA000 profile. Confirm independent behavior and all-off restoration; no rolling back prior gains.
- [ ] Run anchor and switch suites, project checks and `scripts/regress.py check --games` for five relevant local titles only with isolated outputs. Report missing fixtures separately.
- [ ] Review diff and original checkout status, record Mac gameplay and unsigned iOS build evidence separately from pending device tests.
