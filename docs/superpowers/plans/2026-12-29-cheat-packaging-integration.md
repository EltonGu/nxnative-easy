# Cheat Packaging Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use executing-plans to implement this plan task-by-task.

**Goal:** Merge the switchable-cheats feature into the 1.38.4 delivery workflow while preserving external TXT cheats and making built-in `CHEAT_SWITCH` packaging explicit and verifiable.

**Architecture:** Keep the existing host/re-writer implementation and iOS initialization fix. Add the rules at the agent entry point and development reference, and add a packaging audit script that inspects a work folder or final app for build ID, TXT cheats, fixup descriptors, and required resources without changing runtime behavior.

**Tech Stack:** Markdown, Python 3 standard library, existing `patch_nso.py`, `build_ipa.sh`, and project test harness.

**Spec:** `docs/superpowers/specs/2026-12-25-switchable-cheats-design.md` and `docs/reference/cheats.md`.

## Global Constraints

- Cheat files match the first 16 hex digits of the main NSO build ID.
- Built-in `CHEAT_SWITCH` is build-gated and requires patched modules plus `fixups.tsv`.
- iOS code pages remain signed; only data cheats and build-time switch paths run on iOS.
- Existing delivery rules for IPA, RomFS, DMG, shaders, icons, and manuals remain unchanged.
- Do not use `DM_CHEATS_ANY_BUILD=1` for release packaging.

## Review Focus

- A package with only built-in switches must pass without a `.txt` file.
- A package with only external TXT must retain exact build-ID matching.
- A package with neither source must not be reported as containing cheats.
- A mismatched TXT or `CHEAT_SWITCH` build must fail the audit.
- Existing user `.enabled` and `.values` files must remain untouched by iOS initialization.

---

### Task 1: Document the two packaging modes

**Files:**
- Modify: `AGENTS.md:37-40`
- Modify: `docs/development.md:17-37`
- Modify: `dm/games/0100FE500D0CA000/README.md`

- [ ] State external TXT and built-in `CHEAT_SWITCH` as separate packaging paths.
- [ ] State iOS initialization and build-ID constraints.
- [ ] Record FFX as the tested built-in-switch example and its platform limits.
- [ ] Run `python3 -B dm/tools/tests/test_docs.py`.

### Task 2: Add a packaging audit

**Files:**
- Create: `dm/tools/cheat_package_check.py`
- Create: `dm/tools/tests/test_cheat_package_check.py`

- [ ] Implement standard-library-only inspection of a work folder or app directory.
- [ ] Report title/build identity, external TXT count and matching status, and `CHEAT_SWITCH` count from fixups.
- [ ] Exit nonzero for a mismatched build ID or malformed built-in descriptor; allow built-in-only packages.
- [ ] Add tests for TXT-only, built-in-only, empty, and mismatch cases.
- [ ] Run the focused test and the repository documentation tests.

### Task 3: Connect the audit to packaging guidance

**Files:**
- Modify: `docs/development.md` near Cheats
- Modify: `AGENTS.md` near packaging rules

- [ ] Document the exact audit command and expected release gate.
- [ ] Require the audit result and cheat mode in installation manuals.
- [ ] Keep existing delivery skill rules unchanged except for the new cheat-mode checklist reference.

### Task 4: Verify and integrate

- [ ] Run focused cheat tests, docs tests, `git diff --check`, and relevant host tests with `GAME=0100FE500D0CA000`.
- [ ] Review the complete diff for accidental changes to existing delivery behavior.
- [ ] Commit the complete feature and documentation as one merge-ready commit using the repository author rule.
