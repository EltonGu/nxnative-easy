# FFX Family Switchable Cheats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the verified build-time switch framework through the FFX first batch, then the FFX-2 and Final Mission first batches, with exact module identity and evidence-gated delivery.

**Architecture:** Keep the existing `CHEAT_SWITCHES` rewriter and Cheats host model. Add title identity to emitted descriptors and persisted keys, register only fully validated event-triggered code paths, and test each title in isolation before moving to the next.

**Tech Stack:** Python, ARM64 rewriter, C host, existing Mac/iOS build scripts, unittest, project documentation checks.

**Spec:** [FFX family design](../specs/2026-12-28-ffx-family-switchable-cheats-design.md)

## Global Constraints

- Work only in the isolated `feature/switchable-cheats-1.38.4` worktree; do not alter the original checkout, shared tool installations, or existing game builds.
- No runtime executable writes and no guessed offsets.
- Match title ID, full main build ID, and actual target module build ID; ordinal NRO matches are invalid.
- This phase emits only event-triggered compiled paths; no generic periodic data-freeze VM is added.
- A feature with a missing identity, original-word mismatch, conflict, unsupported relocation, or unverified behavior is omitted and recorded as deferred.
- Existing verified FFX HP and gil behavior must remain passing.
- Technical code and documentation remain in English.

## Review Focus

- Title mismatch or same feature name across modules: host rejects it and persisted state does not cross identities (`test_wrong_title`, `test_same_name_cross_module`, `test_restart_identity`).
- Missing TXT: built rows still appear and toggle (`test_built_rows_without_txt`).
- Reload/master-off state: selector bytes clear and no stale effect remains (`test_reload_clears_selector`, `test_master_off_clears_selector`).
- Shared encounter sites: mutually exclusive features are deferred or explicitly exclusive; both-on behavior is tested (`test_encounter_conflict`).
- Persistent values and multipliers: off affects later events only, and each multiplier has an exact numeric value and trigger (`test_off_does_not_rollback`, profile metadata tests).

---

### Task 1: Add title identity to the switch descriptor and host state

**Files:**
- Modify: `dm/tools/patch_nso.py` descriptor emission near the `CHEAT_SWITCH` fixup writer.
- Modify: `dm/host/dm.h` module switch descriptor fields and declaration.
- Modify: `dm/host/loader.c` fixup parser.
- Modify: `dm/host/hle_cheats.c` descriptor matching, persisted key, reload clearing.
- Test: `dm/tools/tests/test_cheat_switch.py`, `dm/host/tests/t_cheats.c`.

**Interfaces:**
- `plan_switches(profile, main_bid, module_bid, image, occupied) -> list` remains the profile validator.
- `dm_switch_parse(module_t *m, const char *line) -> int` accepts a descriptor containing title, main build, module build, feature ID, and label.
- Persisted built-switch key format becomes `@switch:<title>:<main>:<module>:<feature>`.

- [ ] Add failing tests for wrong title, same feature name in another module, and restart state restoration; assert no row/effect on mismatch and exact identity key on match.
- [ ] Run the focused Python and host tests and confirm the new assertions fail before implementation.
- [ ] Extend the descriptor format and parser with title ID; pass title from `DM_GAME` through `patch_nso.py`; make host matching require title, main, and module identities.
- [ ] Clear old selectors before reload and migrate an old pilot key only when main and module match exactly; otherwise ignore it.
- [ ] Run `python3 -B dm/tools/tests/test_cheat_switch.py` and `make -C dm/host/tests GAME=0100BC300CB48000 cheats`; expect all focused and existing host checks to pass.

### Task 2: Lock down FFX first-batch profile data

**Files:**
- Modify: `dm/games/0100FE500D0CA000/patches.py`.
- Modify: `dm/games/0100FE500D0CA000/README.md`.
- Test: `dm/tools/tests/test_cheat_switch.py`.

**Interfaces:**
- Profile entries use `CHEAT_SWITCHES[(title_id, main_bid, module_bid)]` with exact original words and replacement sequences.
- Every emitted feature has a unique lowercase feature ID and an explicit label.

- [ ] Extract and identify the actual FFX gameplay module and disassemble each candidate entry from the supplied `C581C65CD5743ADF.txt`; record module BID, offsets, original words, and why the event path is safe.
- [ ] Add profile metadata/tests for the FFX first-batch candidates: MP, OD, item 99, S.Lv 77, 999999999 hit, encounter modes, and consumables 98. Do not add a candidate without exact original words and a verified trigger.
- [ ] Run focused tests against the real extracted module; assert a wrong module/build emits no rows and one conflicting site removes the complete feature.
- [ ] Update the game note with emitted, deferred, and unverified entries, including exact multiplier policy where applicable.

### Task 3: Verify FFX first batch on Mac and preserve pilot behavior

**Files:**
- Modify: `dm/games/0100FE500D0CA000/README.md` with evidence only.
- Test: isolated FFX build/run under `.../0100FE500D0CA000-work/switchable`.

- [ ] Build the FFX Mac artifact with the highest available version and keep extracted inputs in the private NSP work area.
- [ ] Verify the Cheats list exposes built rows without a TXT, each switch is independent, master off clears all selectors, and reload does not carry an FFX switch into X-2 modules.
- [ ] For every emitted first-batch entry, capture off baseline, on behavior, off-after-on behavior, and evidence path; record persistent-value behavior separately from event behavior.
- [ ] Re-run the existing HP/gil boss test and confirm HP on/off and gil behavior remain unchanged.
- [ ] Do not advance to FFX-2 until identity, off behavior, and the existing HP/gil regression all pass. Deferred entries remain out of the list.

### Task 4: Add and validate FFX-2 first-batch profile

**Files:**
- Modify: `dm/games/0100FE500D0CA000/patches.py` or the selected per-program profile representation.
- Modify: `dm/games/0100FE500D0CA000/README.md`.
- Test: `dm/tools/tests/test_cheat_switch.py`, `dm/host/tests/t_cheats.c`, isolated FFX-2 Mac run.

- [ ] Extract the FFX-2 gameplay NRO and record its exact module BID; do not reuse FFX offsets or ordinal assumptions.
- [ ] Add only validated first-batch entries: gil, HP, MP, consumable behavior, instant kill, enemy stop, post-battle EXP with an exact multiplier/trigger, consumables 98, accessories 98, and countdown.
- [ ] Explicitly classify random encounter entries as emitted, mutually exclusive, or deferred after conflict analysis.
- [ ] Run identity, conflict, missing-TXT, reload, master-off, and cross-module tests before Mac gameplay.
- [ ] Gate progression on FFX-2 static and Mac evidence; record deferred items with reasons.

### Task 5: Add and validate Final Mission first-batch profile

**Files:**
- Modify: the selected profile data file for Final Mission.
- Modify: `dm/games/0100FE500D0CA000/README.md` or a separate note if the program needs one.
- Test: focused switch tests, host tests, isolated Final Mission Mac run.

- [ ] Extract Final Mission and record its exact module BID; verify it is not the FFX-2 gameplay module.
- [ ] Add only validated entries: gil 7777777, HP, MP, magic books, instant kill, exact EXP multiplier/trigger, player no abnormal status, enemy sleep, and max dress synthesis level.
- [ ] Test all identity and state isolation cases against FFX and FFX-2.
- [ ] Verify each emitted behavior off/on/off on Mac and document persistent-value limits.
- [ ] Gate unified regression and packaging on Final Mission's identity and off-behavior checks.

### Task 6: Unified regression, documentation, and unsigned IPA

**Files:**
- Modify: `docs/reference/cheats.md` only for general mechanism findings.
- Modify: affected game notes and generated symptom index.

- [ ] Run `python3 -B dm/tools/tests/test_cheat_switch.py`.
- [ ] Run `make -C dm/host/tests GAME=0100BC300CB48000 cheats` and verify the full host count remains passing.
- [ ] Run `python3 -B dm/tools/tests/test_docs.py`, `python3 -B dm/tools/docs_symptoms.py`, and `git diff --check`.
- [ ] Run the relevant isolated `scripts/regress.py check --games` set; report baseline fixture failures separately and do not relabel them as feature passes.
- [ ] Build the unsigned IPA with packaged shaders; verify descriptor presence, shader presence, and no runtime executable-write path.
- [ ] Review the full diff and original checkout status. Do not commit, merge, push, sign, or install without a later explicit request.
