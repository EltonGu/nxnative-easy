# Violet Full Coverage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrate a reusable iOS build-time cheat adaptation framework into the normal game build and agent workflow, using all 64 Violet 4.0.0 source features and safe reset as first-game end-to-end acceptance.

**Architecture:** Compile shared code sites once with variant dispatch into signed executable allocations. Resolve feature options and dependencies into validated RW/NX state, using immutable exact-build manifests and existing UI/preferences.

**Tech Stack:** Python, AArch64, Objective-C/C, existing NSO rewriter and native tests.

**Spec:** `docs/superpowers/specs/2026-12-30-violet-full-coverage-design.md`

## Global Constraints

- Exact title `01008F6008C5E000`, main/module `709bfd66115298640155fcc4979dba15`.
- Each of 65 substantive source ordinals maps to implementation or an explicit unresolved blocker. Any missing effect leaves full coverage incomplete.
- iOS executes only pre-signed code. Runtime state is RW/NX.
- Retain boolean descriptor compatibility and exact-build identity/payload checks.
- Use actual extracted originals, including four mismatches in source restore.
- Commit only when the user asks. Do not sign/install on user devices.

## Review Focus

- Invalid selector falls back to original with exact SP/register/NZCV preservation.
- Mutually exclusive variants never compete as independent writers.
- Original calls retain guest LR and return-PC semantics.
- Source caves/literals are relocated, and stale encounter/default-form writes are corrected with evidence.
- Every selected source effect appears in final package coverage and manual test checklist.

### Task 0: Normal build and agent workflow integration

**Files:** `scripts/build_ipa_from_nsp.py`, `dm/tools/cheat_orchestration.py`, `dm/tools/tests/test_nsp_feature_orchestration.py`, `docs/reference/cheats.md`, `AGENTS.md`.

**Interfaces:** Normal CLI exposes explicit cheat package mode with production default. Every entry program, sibling program, NRO re-resolution, shader-finalization and cached repack carries the same package mode. Candidate notes and coverage remain external build reports. Exact-build profile recipes are discovered through existing profile selection.

- [x] Add failing tests for normal-entry candidate mode and propagation across every preparation call, plus production default and rejected invalid mode.
- [ ] Implement CLI plumbing and preserve independent final package-policy validation.
- [x] Document the agent loop for new formats and game-specific semantic analysis, reuse and persistence of reviewed recipes, full-coverage reporting and normative delivery.
- [ ] Verify a candidate is built without external wrapper monkeypatches. Pending production evidence remains distinct from missing implementation.

### Task 1: Complete coverage model

**Files:** Create `dm/tools/violet_cheat_coverage.py` and `dm/tools/tests/test_violet_full_coverage.py`.

**Interfaces:** `coverage_rows() -> list[dict]` describes each ordinal, source label, family, role, dependencies and implementation status. Initial status is explicitly unimplemented, never ready.

- [x] Write failing tests asserting 65 unique ordinals, 64 gameplay rows plus reset, all 25 nature choices, 5 candy choices and complete source-label matching.
- [x] Implement the map from the exact source with source digest and named families.
- [x] Run focused tests. The map is a tracking input and cannot authorize package retention. Dependencies remain explicitly unreviewed. External source evidence is checked when available, while portable invariants run on clean checkouts.

### Task 2: Pure variant emitter

**Files:** Modify `dm/tools/cheat_switch.py`; create `dm/tools/tests/test_cheat_variants.py`.

**Interfaces:** `variant_trampoline(off, entry, selector, original, variants)` emits original at selector 0/unknown and ordered replacement words for selectors 1..N. Existing `trampoline` remains compatible. Inputs support only proven position-independent straight-line guest words in this first layer.

- [ ] Write failing executable path tests for zero, all 25 nature values, five candy values, unknown bytes, SP-relative original loads, scratch register restoration and NZCV preservation.
- [x] Implement flag-neutral dispatch, restore scratch and SP before guest instruction, enforce branch reach and byte selector capacity. Callers still validate guest instruction portability, disjoint executable placement and stack scratch availability.
- [x] Run new and existing switch tests. Preserve boolean emitter tests. Parent ran native Darwin ARM64 fixtures with 5, 25 and 255 variants, each across all 256 selector bytes, verifying exact x16, NZCV and SP-relative original behavior. Four variant tests and 44 existing switch/build/audit/package tests passed.

### Task 3: Shared-site authoring and host state

**Files:** `dm/tools/cheat_switch.py`, `dm/tools/patch_nso.py`, `dm/tools/cheat_release.py`, `dm/tools/cheat_package_check.py`, `dm/host/dm.h`, `dm/host/cheat_manifest.m`, `dm/host/hle_cheats.c`, `dm/host/cheat_state.m`, relevant tests.

**Interfaces:** Finalize canonical per-site variants and feature-to-choice mapping after Task 2 review. Version the new descriptor format, preserve old descriptors and bind exact build, state bounds and code hashes.

- [ ] Add failing roundtrip tests for shared site ownership, multi-site selection, selector bounds, mutual exclusion, defaults, master/safe mode and persistence.
- [ ] Implement coordinated authoring, finalization and host state publication, failing if selected sites are omitted.
- [ ] Integrate candy, all natures, 6 IVs, Destiny Knot and reviewed camera effects.
- [ ] Verify emitted image and native state behavior for every option.

### Task 4: Control flow and cave recipes

**Files:** Dedicated `dm/tools/cheat_control_flow.py`, switch/rewriter integration, exact Violet profile and tests.

- [ ] Add failing taken/untaken branch, direct/indirect call LR, relocated literal, internal cave branch and external continuation tests.
- [ ] Implement reviewed branch/call relocation with explicit targets and preserved original paths.
- [ ] Verify and integrate capture, EXP share, shiny, abilities, evolution, eggs and IV Judge.
- [ ] Relocate battle/item payloads, check register liveness and chained hook combinations.
- [ ] Verify encounter rebase candidate at `00DEF3B0` and stack fields, implement typed species/form/item/level state and defaults.

### Task 5: Timing, reset and final packages

**Files:** Exact Violet profile, host data/state integration, coverage records, build reports and delivery manuals.

- [ ] Add speed-button progression, FPS ownership, reset and relaunch tests.
- [ ] Implement one timing-state owner, safe reset and localized full feature inventory.
- [ ] Run all cheat/packaging/native tests and relevant gameplay regression.
- [ ] Build fresh Mac/iOS candidates and strict-check their actual resources against all implemented source ordinals.
- [ ] Deliver packages with all 64 effects reachable and reset action, or leave task incomplete with exact missing rows. Actual gameplay validation remains separately recorded.
